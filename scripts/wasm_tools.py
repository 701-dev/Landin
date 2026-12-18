"""Install the Linux x86-64 gate's Wasmtime Python package and Node binary."""

import argparse
from pathlib import Path
import tarfile
import zipfile

import fetch_inputs


NODE = "node-v24.19.0-linux-x64"
PINS = {
    "node.tar.xz": {
        "url": f"https://nodejs.org/dist/v24.19.0/{NODE}.tar.xz",
        "sha256": "14b342e71204f811bde6153be8e04b62aef63c236fef92b55f9c83154b409647",
    },
    "wasmtime.whl": {
        "url": ("https://files.pythonhosted.org/packages/37/86/"
                "b15ec450e98047a9a468f6c883ebe3fba259ea6ddd2503f20aa450c3e957/"
                "wasmtime-51.0.0-py3-none-manylinux1_x86_64.whl"),
        "sha256": "cb4a48bae3de3c0ca99a67e05debbe4bfe48bea7f25ac71ee42fb3fd681ef93c",
    },
}


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("destination", type=Path)
    parser.add_argument("--cache", type=Path,
                        default=Path.home() / ".cache/landin/wasm-archives")
    args = parser.parse_args()
    # Cache only the archives. Check both pins even on a cache hit.
    try:
        node, wheel = [fetch_inputs.fetch(name, PINS, args.cache)
                       for name in ("node.tar.xz", "wasmtime.whl")]
    except fetch_inputs.InputError as error:
        parser.error(str(error))
    with zipfile.ZipFile(wheel) as package:
        package.extractall(args.destination)
    with tarfile.open(node) as archive:
        binary = args.destination / "node"
        binary.write_bytes(archive.extractfile(f"{NODE}/bin/node").read())
        binary.chmod(0o755)


if __name__ == "__main__":
    main()
