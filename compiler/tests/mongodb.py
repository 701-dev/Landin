"""Run from the root with mongod, mongos and PyMongo. Pass the C driver lib directory."""
from contextlib import ExitStack
from datetime import datetime
import os
from pathlib import Path
import socket
import subprocess
import sys
import tempfile

from bson import Binary, ObjectId
from pymongo import MongoClient


def stop(process):
    process.terminate()
    try:
        process.wait(timeout=30)
    except subprocess.TimeoutExpired:
        process.kill()
        process.wait()


def start(stack, root, name, *options):
    with socket.socket() as sock:
        sock.bind(("127.0.0.1", 0))
        port = sock.getsockname()[1]
    address = f"127.0.0.1:{port}"
    args = ["mongos" if name == "router" else "mongod",
            "--bind_ip", "127.0.0.1", "--port", str(port),
            "--logpath", str(root / (name + ".log")), *options]
    if name != "router":
        (root / name).mkdir()
        args.extend(["--dbpath", str(root / name), "--wiredTigerCacheSizeGB", "0.25"])
    process = subprocess.Popen(args)
    stack.callback(stop, process)
    client = stack.enter_context(MongoClient(address, directConnection=True,
                                             serverSelectionTimeoutMS=20000))
    client.admin.command("ping")
    if "--replSet" in options:
        client.admin.command("replSetInitiate", {
            "_id": name, "members": [{"_id": 0, "host": address}]})
        with stack.enter_context(MongoClient(address, replicaSet=name)) as rs:
            rs.admin.command("ping")
    return address, client


def exercise(program, endpoint, direct):
    address, client = endpoint
    uri = f"mongodb://{address}/?serverSelectionTimeoutMS=10000"
    if direct:
        uri += "&directConnection=true"
    def kills():
        commands = client.admin.command("serverStatus")["metrics"]["commands"]
        return commands["killCursors"]["total"]

    before = kills()
    subprocess.run([program], env=dict(os.environ, MONGODB_URI=uri), check=True, timeout=60)
    if kills() <= before:
        raise RuntimeError("no killCursors on early exit")
    rows = list(client.inventory.items.find())
    if rows != [{"_id": ObjectId("0123456789abcdef01234567"),
                 "day": datetime(1969, 12, 31, 23, 59, 59),
                 "data": Binary(bytes([255, 0, 42]), 128)}]:
        raise RuntimeError(rows)
    print("standalone passed" if direct else "sharded through mongos passed", flush=True)


def run(root, lib):
    refine = Path("compiler/ada/build") / os.environ["LANDIN_BUILD_TAG"] / "debug/bin/refine"
    program = root / "client"
    compile_args = [refine, "compile", "--library=.", "--link=libc"]
    unused = root / "unused.ldn"
    unused.write_text("public main: () -> (code: i32) =\n    code = 0\nend main\n")
    subprocess.run([*compile_args, unused, "-o", program], check=True)
    deps = subprocess.check_output(["readelf", "-d", program])
    if b"libmongoc" in deps or b"libbson" in deps:
        raise RuntimeError(deps)
    subprocess.run([*compile_args, "-L", lib,
                    "compiler/tests/fixtures/end-to-end/mongodb-documents/main.ldn",
                    "-o", program], check=True)
    with ExitStack() as stack:
        exercise(program, start(stack, root, "standalone"), True)
    with ExitStack() as stack:
        config, _ = start(stack, root, "cfg", "--configsvr", "--replSet", "cfg")
        shard, _ = start(stack, root, "data", "--shardsvr", "--replSet", "data")
        router = start(stack, root, "router", "--configdb", "cfg/" + config)
        client = router[1]
        client.admin.command("addShard", "data/" + shard)
        client.admin.command("shardCollection", "inventory.items", key={"_id": 1})
        if not client.config.collections.find_one({"_id": "inventory.items", "key": {"_id": 1}}):
            raise RuntimeError("missing shard metadata")
        exercise(program, router, False)


if __name__ == "__main__":
    with tempfile.TemporaryDirectory() as work:
        run(Path(work), sys.argv[1])
