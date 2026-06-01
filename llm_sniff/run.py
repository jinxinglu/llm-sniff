import argparse
import subprocess
import sys
from pathlib import Path


def main():
    parser = argparse.ArgumentParser(description="LLM Sniff — capture LLM API traffic")
    parser.add_argument("-p", "--port", type=int, default=9999, help="Proxy listen port (default: 9999)")
    parser.add_argument("-o", "--output", type=str, default=".", help="Output directory for JSONL files (default: current dir)")
    args = parser.parse_args()

    addon_path = Path(__file__).parent / "addon.py"
    wrapper = Path(__file__).parent / "_run_addon.py"
    root = Path(__file__).parent.parent.as_posix()
    wrapper.write_text(
        f'import sys; sys.path.insert(0, r"{root}")\n'
        "from llm_sniff.addon import LLMSniffAddon\n"
        f'addons = [LLMSniffAddon(output_dir=r"{args.output}")]\n'
    )

    cmd = [
        "mitmdump",
        "-p", str(args.port),
        "-s", str(wrapper),
    ]
    print(f"LLM Sniff proxy listening on :{args.port}")
    print(f"Output directory: {args.output}")
    print(f"Usage: HTTPS_PROXY=http://localhost:{args.port} NODE_TLS_REJECT_UNAUTHORIZED=0 claude")
    print("---")
    try:
        subprocess.run(cmd)
    except KeyboardInterrupt:
        pass
    finally:
        if wrapper.exists():
            wrapper.unlink()


if __name__ == "__main__":
    main()
