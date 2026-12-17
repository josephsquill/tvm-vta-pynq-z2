"""Ch 17 board worker: vta.exec.rpc_server plus --custom-addr.

Same as `python3 -m vta.exec.rpc_server --tracker=... --key=pynq`, but it also passes custom_addr
to tvm.rpc.Server. That lets the worker register through an SSH reverse tunnel
(tracker at 127.0.0.1 on the board) while the host still connects straight to 192.168.2.99.
Needed because the Windows firewall blocks board -> host TCP 9190. No TVM sources are changed.
"""
import argparse
import logging

from tvm import rpc


def server_init_callback():
    # pylint: disable=import-outside-toplevel
    import tvm
    import vta.exec.rpc_server

    tvm.register_func("tvm.rpc.server.start", vta.exec.rpc_server.server_start, override=True)


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--host", default="0.0.0.0")
    parser.add_argument("--port", type=int, default=9091)
    parser.add_argument("--port-end", type=int, default=9199)
    parser.add_argument("--key", default="pynq")
    parser.add_argument("--tracker", required=True)
    parser.add_argument("--custom-addr", default=None)
    args = parser.parse_args()
    logging.basicConfig(level=logging.INFO)
    url, port = args.tracker.split(":")
    server = rpc.Server(
        args.host,
        args.port,
        args.port_end,
        key=args.key,
        tracker_addr=(url, int(port)),
        server_init_callback=server_init_callback,
        custom_addr=args.custom_addr,
    )
    server.proc.join()


if __name__ == "__main__":
    main()
