#!/usr/bin/env python3
"""Rent one dedicated timing machine. See docs/measurement.md for timer setup."""

import argparse
from datetime import datetime, timezone
import fcntl
import http.client
import ipaddress
import shutil
import json
import os
from pathlib import Path
import re
import shlex
import signal
import subprocess as sp
import sys
import tarfile
import time
import uuid

HERE = Path(__file__).resolve().parent
STATE = Path.home() / ".local/state/landin/measurebox"
CONFIG = Path.home() / ".config/landin"
NAME = "landin-measurebox"
LIMIT = 13500
RETRY = {"uniqueness_error", "resource_unavailable", "placement_error"}


class CloudError(RuntimeError):
    pass


class Refusal(RuntimeError):
    """An actionable request error already visible to the caller."""


class Unavailable(CloudError):
    """Only creation conflicts and capacity errors can be queued."""


def api(method, path, data=None):
    token = next((line.split("=", 1)[1].strip().strip("\"'")
                  for line in (CONFIG / "hetzner-cloud.env").read_text().splitlines()
                  if line.removeprefix("export ").startswith("HCLOUD_TOKEN=")), "")
    if not re.fullmatch("[a-zA-Z0-9_-]+", token):
        raise RuntimeError("check HCLOUD_TOKEN in hetzner-cloud.env")
    conn = http.client.HTTPSConnection("api.hetzner.cloud", timeout=20)
    try:
        conn.request(method, "/v1/" + path, json.dumps(data) if data else None,
                     {"Authorization": "Bearer " + token, "Content-Type": "application/json"})
        response = conn.getresponse()
        payload = response.read()
        if response.status == 404 and method in ("GET", "DELETE") and "/" in path:
            return None
        result = json.loads(payload) if payload else {}
        if not 200 <= response.status < 300:
            code = result.get("error", {}).get("code", str(response.status))
            if method == "POST" and path == "servers" and code in RETRY:
                raise Unavailable(code)
            raise CloudError(code)
        return result
    finally:
        conn.close()


def resources(kind):
    page = 1
    while page:
        result = api("GET", f"{kind}?page={page}&per_page=50")
        yield from result[kind]
        page = result["meta"]["pagination"]["next_page"]


def created(row):
    return datetime.fromisoformat(row["created"].replace("Z", "+00:00")).timestamp()


def expiry(row):
    try:
        seconds = int(row["labels"]["seconds"])
    except (ValueError, KeyError):
        seconds = LIMIT
    return created(row) + max(0, min(seconds, LIMIT))


def lease(row):
    labels = row.get("labels", {})
    value = labels.get("lease", "")
    if labels.get("landin") == "measurebox" and re.fullmatch("[0-9a-f]{32}", value):
        return value


def alarm(message):
    (STATE / ("alarm-" + uuid.uuid4().hex)).write_text(message + "\n")
    print(message, file=sys.stderr)


def deliver():
    # The host owns the manager address and notification transport.
    for path in STATE.glob("alarm-*"):
        try:
            with path.open() as stream:
                sp.run([CONFIG / "measurebox-notify"], stdin=stream, timeout=10, check=True)
            path.unlink(missing_ok=True)
        except (OSError, sp.SubprocessError) as error:
            print(f"undelivered {path}: {error}", file=sys.stderr)


def log(row, event, *, missing=False):
    tag = lease(row)
    marker = STATE / tag / "active"
    with (STATE / "rentals.jsonl").open("a+") as stream:
        fcntl.flock(stream, fcntl.LOCK_EX)
        now = time.time()
        entry = dict(row["labels"], server=row["id"])
        if event == "deleted":
            # A concurrent cleanup may have logged this server already.
            stream.seek(0)
            for line in stream:
                try:
                    prior = json.loads(line)
                except ValueError:
                    continue
                if prior.get("lease") == tag and prior.get("server") == row["id"]:
                    if prior["event"] == "deleted":
                        marker.unlink(missing_ok=True)
                        return
                    entry = prior
        if missing:
            if not marker.exists():
                return
            alarm(f"rental missing from API: {row['id']}")
            (marker.parent / "id").unlink(missing_ok=True)
            if "created" not in entry:
                marker.unlink(missing_ok=True)
                return
            entry["upper_bound"] = True
        else:
            entry["created"] = row["created"]
        entry.update(event=event, at=now, hours=(now-created(entry))/3600)
        print(json.dumps(entry), file=stream, flush=True)
        if event == "deleted":
            marker.unlink(missing_ok=True)


def reconcile(marker, started):
    # The backup has its own log. Bound the duration at first confirmed absence.
    try:
        if marker.stat().st_mtime >= started - 60:
            return
        server = int(marker.read_text())
    except FileNotFoundError:
        return
    except ValueError:
        alarm(f"invalid rental marker: {marker}")
        return
    row = dict(id=server, labels=dict(landin="measurebox", lease=marker.parent.name))
    if lease(row) and api("GET", f"servers/{server}") is None:
        log(row, "deleted", missing=True)


def delete(kind, row):
    path = f"{kind}/{int(row['id'])}"
    # Recheck ownership by immutable id, including after a lost POST reply.
    current = api("GET", path)
    if current is None:
        return
    if not lease(row) or lease(current[kind[:-1]]) != lease(row):
        raise RuntimeError(f"ownership changed for {path}")
    missing = api("DELETE", path) is None
    for _ in range(24):
        if api("GET", path) is None:
            if kind == "servers":
                log(row, "deleted", missing=missing)
            return
        time.sleep(5)
    raise RuntimeError(f"deletion unconfirmed for {path}")


def gone(row):
    record = STATE / lease(row) / "owner.json"
    if not record.exists():
        return False
    try:
        owner = json.loads(record.read_text())
        if owner["unit"]:
            result = sp.run(["systemctl", "--user", "is-active", owner["unit"]],
                            timeout=10, capture_output=True, text=True)
            return result.stdout.strip() in ("inactive", "failed", "unknown")
        # SIGKILL releases the lock. A successful handoff unlinks the
        # marker before releasing it, even if a reaper already opened it.
        setup_lock = record.with_name("setup")
        try:
            with setup_lock.open() as stream:
                fcntl.flock(stream, fcntl.LOCK_EX | fcntl.LOCK_NB)
                if setup_lock.exists():
                    return True
        except FileNotFoundError:
            pass
        info = json.loads(sp.check_output(["paseo", "inspect", owner["agent"], "-o", "json"],
                                          timeout=10))
        return info["Id"] == owner["agent"] and info["Archived"] is True
    except (OSError, sp.SubprocessError, ValueError, KeyError, TypeError):
        return False


def reap(backup=False, daily=False):
    started = time.time()
    servers = list(resources("servers"))
    live = set()
    removed = set()
    for row in servers:
        tag = lease(row)
        if not tag:
            if daily:
                alarm(f"unmanaged server {row['id']} {row['name']}")
            continue
        known = (STATE / tag / "owner.json").exists()
        if not backup and not known:
            alarm(f"unrecorded rental {row['id']}")
        expired = time.time() >= expiry(row) + (300 if backup else 0)
        if expired or (not backup and gone(row)):
            if expired:
                alarm(f"rental {row['id']} reached expiry")
            delete("servers", row)
            removed.add(tag)
        else:
            live.add(tag)
    for key in list(resources("ssh_keys")):
        tag = lease(key)
        if not tag:
            if daily:
                alarm(f"unmanaged ssh key {key['id']} {key['name']}")
        elif tag in removed or (tag not in live and
                                time.time() - int(key["labels"].get("issued", "0")) >= 300):
            # Allow for a create in flight and a stale server snapshot.
            if not any(lease(s) == tag for s in resources("servers")):
                delete("ssh_keys", key)
                (STATE / tag / "id").unlink(missing_ok=True)

    # Accounting lookups must not delay cleanup of listed resources.
    if not backup:
        seen = {lease(s) for s in servers}
        for marker in STATE.glob("*/active"):
            if marker.parent.name not in seen:
                reconcile(marker, started)


def healthy():
    stamp = STATE / "timer-ok"
    if (not stamp.exists() or not 0 <= time.time() - stamp.stat().st_mtime <= 900
            or sp.run(["systemctl", "--user", "is-active", "--quiet",
                       "measurebox-reap.timer"], timeout=10).returncode):
        raise Refusal("restore measurebox-reap.timer and a successful pass within 15 min")


def available(own_id=None):
    for row in resources("servers"):
        if row["id"] == own_id:
            continue
        if row["server_type"]["name"] == "ccx33" or row["name"] == NAME:
            describe(row)
            raise Unavailable("uniqueness_error")


def describe(row):
    end = datetime.fromtimestamp(expiry(row), timezone.utc).isoformat() if lease(row) else "unknown"
    print(row["id"], row["name"], row["labels"].get("item", "unknown"), "expires", end,
          flush=True)


def cleanup(tag, server=None, key=None):
    # Prefer the POST receipts. A lost response leaves only the lease to go by.
    for kind, receipt in (("servers", server), ("ssh_keys", key)):
        if receipt is not None:
            if lease(receipt) != tag:
                raise RuntimeError(f"unexpected {kind} ownership for {tag}")
            delete(kind, receipt)
        else:
            for row in list(resources(kind)):
                if lease(row) == tag:
                    delete(kind, row)
    (STATE / tag / "id").unlink(missing_ok=True)


def ssh(row, command=None, **kwargs):
    folder = STATE / lease(row)
    ip = ipaddress.IPv4Address(row["public_net"]["ipv4"]["ip"])
    args = ["ssh", "-F", "/dev/null", "-i", folder / "id", "-o", "IdentitiesOnly=yes",
            "-o", "UserKnownHostsFile=" + str(folder / "hosts"), "-o",
            "StrictHostKeyChecking=accept-new", "-o", "ServerAliveInterval=30",
            "-o", "ConnectTimeout=10", "root@" + str(ip)]
    if command:
        args.append(command)
    return sp.run(args, timeout=max(1, expiry(row)-time.time()), **kwargs)


def setup():
    pins = (HERE.parent / "environments/pins.sh").read_text()
    cache, key = [re.search("^LANDIN_NIX_PACKAGES_" + name + "=(.+)$", pins, re.M)[1]
                  for name in ("CACHE", "KEY")]
    return f"""set -eu
export DEBIAN_FRONTEND=noninteractive
apt-get update -q
apt-get install -yq curl xz-utils git python3 strace util-linux
curl -fsSL https://nixos.org/nix/install -o /root/install
bash /root/install --daemon --yes
cat >> /etc/nix/nix.conf <<CONF
experimental-features = nix-command flakes
extra-substituters = {cache}
extra-trusted-public-keys = {key}
CONF
systemctl restart nix-daemon
mkdir /root/results
lscpu > /root/results/cpu.txt
"""


def benchmark(row, args):
    folder = STATE / lease(row)
    prefix = "export PATH=/nix/var/nix/profiles/default/bin:/root/.nix-profile/bin:$PATH; "
    for side in ("base", "candidate"):
        commit = getattr(args, side)
        # Send just this commit and its tree, without ancestors or local refs.
        objects = sp.check_output(["git", "rev-list", "--objects", "--no-object-names",
                                   commit + "^{tree}"], text=True)
        with (folder / "tree.pack").open("w+b") as stream:
            sp.run(["git", "pack-objects", "--stdout"], input=commit+"\n"+objects,
                   text=True, stdout=stream, check=True)
            stream.seek(0)
            ssh(row, prefix + f"set -e; mkdir {side}; cd {side}; git init -q; "
                "git index-pack --stdin; "
                f"echo {commit} > .git/shallow; git checkout -q --detach {commit}; "
                f"git rev-parse HEAD > /root/results/{side}.commit; "
                "LANDIN_BUILD_MODE=release nix develop -c ./scripts/dev-build.sh --compiler-only",
                stdin=stream, check=True)
        (folder / "tree.pack").unlink()
    for index, side in enumerate(("base", "candidate") * 3):
        out = f"/root/results/{index}-{side}"
        argv = shlex.join(arg.replace("{refine}", f"/root/{side}/refine").replace("{out}", out)
                          for arg in args.command)
        script = f"""set -eu
cd {side}
ln -sf "$PWD"/compiler/ada/build/*/release/bin/refine refine
test -x refine
mkdir {out}
cat /proc/loadavg >> {out}/load
export elapsed={out}/seconds
nix develop -c taskset -c 3 bash -c 'exec 3>&2; TIMEFORMAT=%R; {{ time "$@" 2>&3; }} 2>"$elapsed"' \
  sample {argv} > {out}/stdout
cat /proc/loadavg >> {out}/load
"""
        ssh(row, prefix + "bash -s", input=script.encode(), check=True)
    with (folder / "results.tar").open("w+b") as stream:
        ssh(row, "tar -cf - results", stdout=stream, check=True)
        stream.seek(0)
        with tarfile.open(fileobj=stream) as archive:
            archive.extractall(folder, filter="data")
    (folder / "results.tar").unlink()
    print(folder / "results")


def rent(args, unit):
    deadline = time.monotonic() + args.wait
    while True:
        tag = uuid.uuid4().hex
        folder = STATE / tag
        keep = posted = False
        row = key = driver = None
        try:
            reap()
            healthy()
            available()
            if not shutil.which("ssh") or not shutil.which("ssh-keygen"):
                raise Refusal("install OpenSSH before renting")
            folder.mkdir()
            labels = dict(landin="measurebox", lease=tag, item=args.item,
                          seconds=str(int(args.hours*3600)), agent=args.agent, mode=args.action)
            (folder / "owner.json").write_text(json.dumps(dict(labels, unit=unit)))
            if args.action == "hold":
                driver = (folder / "setup").open("x")
                fcntl.flock(driver, fcntl.LOCK_EX)
            sp.run(["ssh-keygen", "-q", "-t", "ed25519", "-N", "", "-C", NAME,
                    "-f", folder / "id"], check=True)
            healthy()
            posted = True
            key = api("POST", "ssh_keys", dict(name=NAME+"-"+tag,
                      labels=dict(labels, issued=str(int(time.time()))),
                      public_key=(folder / "id.pub").read_text().strip()))["ssh_key"]
            row = api("POST", "servers", dict(name=NAME, labels=labels, server_type="ccx33",
                      location="fsn1", image="debian-13", ssh_keys=[key["id"]]))["server"]
            (folder / "active").write_text(str(row["id"]))
            log(row, "created")
            describe(row)
            available(row["id"])  # A legacy creator may have raced the preflight.
            for _ in range(60):
                if time.time() >= expiry(row):
                    raise RuntimeError("expired during setup")
                if ssh(row, "true").returncode == 0:
                    break
                time.sleep(10)
            else:
                raise RuntimeError("SSH did not become ready")
            ssh(row, "bash -s", input=setup().encode(), check=True)
            if args.action == "run":
                benchmark(row, args)
            else:
                (folder / "setup").unlink()
                keep = True
            return
        except Unavailable as error:
            if time.monotonic() >= deadline:
                raise
            print("waiting:", error, flush=True)
        finally:
            if driver:
                driver.close()
            if not keep:
                if posted:
                    cleanup(tag, row, key)
                elif folder.exists():
                    (folder / "id").unlink(missing_ok=True)
        time.sleep(max(0, min(30, deadline-time.monotonic())))


def timer(args):
    # Notification failures must never postpone deletion.
    try:
        for attempt in range(3):
            try:
                reap(args.backup, args.daily)
                break
            except (RuntimeError, OSError, http.client.HTTPException) as error:
                if not args.backup or attempt == 2:
                    raise
                alarm(f"backup pass failed: {error}")
                time.sleep(10)
        if args.timer:
            (STATE / "timer-ok").touch()
    finally:
        deliver()


def dispatch(args):
    if args.action == "reap":
        timer(args)
    elif args.action == "list":
        for row in resources("servers"):
            describe(row)
        for key in resources("ssh_keys"):
            print("ssh key", key["id"], key["name"])
    elif args.action in ("ssh", "drop"):
        matches = [s for s in resources("servers")
                   if lease(s) and s["labels"].get("item") == args.item]
        if len(matches) != 1:
            raise Refusal("expected one matching rental; check measurebox list")
        if args.action == "drop":
            cleanup(lease(matches[0]), matches[0])
        else:
            ssh(matches[0], check=True)
    else:
        unit = ""
        if args.action == "run":
            unit = Path(Path("/proc/self/cgroup").read_text().strip().split("::")[-1]).name
            if not (unit.startswith("landin-run-") and unit.endswith(".scope")):
                raise Refusal("start run under run_logged.py --detach --light --require-scope")
        rent(args, unit)


def parse(argv):
    parser = argparse.ArgumentParser(prog="measurebox", description=__doc__)
    actions = parser.add_subparsers(dest="action", required=True)
    actions.add_parser("list")
    sweep = actions.add_parser("reap")
    modes = sweep.add_mutually_exclusive_group()
    modes.add_argument("--timer", action="store_true", help="primary scheduled pass")
    modes.add_argument("--backup", action="store_true", help="time only, five minutes later")
    sweep.add_argument("--daily", action="store_true", help="also report unmanaged resources")
    for action in ("ssh", "drop", "hold", "run"):
        sub = actions.add_parser(action)
        sub.add_argument("item")
        if action in ("hold", "run"):
            sub.add_argument("--hours", type=float, default=2)
            sub.add_argument("--wait", type=int, default=0, metavar="SECONDS")
        if action == "run":
            sub.add_argument("--base", required=True)
            sub.add_argument("--candidate", required=True)
    split = argv.index("--") if "--" in argv else len(argv)
    args = parser.parse_args(argv[:split])
    if args.action == "run":
        args.command = argv[split+1:]
        if not args.command:
            parser.error("run needs -- COMMAND with {refine} and {out}")
        for side in ("base", "candidate"):
            try:
                value = sp.check_output(["git", "rev-parse", "--verify", "--end-of-options",
                                         getattr(args, side)+"^{commit}"], text=True).strip()
            except sp.CalledProcessError as error:
                raise Refusal(f"check --{side}: expected a committed revision") from error
            setattr(args, side, value)
    elif split != len(argv):
        parser.error("only run takes a command")
    if hasattr(args, "hours"):
        if not 1 <= args.hours*3600 <= LIMIT or args.wait < 0:
            parser.error("use 1 second to 3.75 hours and nonnegative --wait")
        args.agent = os.environ.get("PASEO_AGENT_ID", "")
        for value in (args.item, args.agent):
            if not re.fullmatch(r"[a-zA-Z0-9][a-zA-Z0-9_.-]{0,61}[a-zA-Z0-9]|[a-zA-Z0-9]", value):
                parser.error("set ITEM and PASEO_AGENT_ID to valid cloud labels")
    return args


def stop(signum, frame):
    signal.signal(signum, signal.SIG_IGN)
    raise KeyboardInterrupt


def main():
    os.umask(0o077)
    STATE.mkdir(parents=True, exist_ok=True)
    signal.signal(signal.SIGTERM, stop)
    try:
        dispatch(parse(sys.argv[1:]))
    except KeyboardInterrupt:
        return 130
    except Exception as error:
        if not isinstance(error, (Unavailable, Refusal)):
            alarm(str(error))
        else:
            print(error, file=sys.stderr)
        return 1
    return 0


if __name__ == "__main__":
    sys.exit(main())
