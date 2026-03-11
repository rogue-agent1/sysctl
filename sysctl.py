#!/usr/bin/env python3
"""sysctl - Cross-platform system information reporter.

Single-file, zero-dependency CLI. Works on macOS, Linux, and Windows.
"""

import sys
import argparse
import os
import platform
import socket
import subprocess
import json
from datetime import datetime


def run(cmd):
    try:
        return subprocess.check_output(cmd, shell=True, text=True, stderr=subprocess.DEVNULL).strip()
    except (subprocess.CalledProcessError, FileNotFoundError):
        return None


def get_cpu():
    info = {"arch": platform.machine(), "cores": os.cpu_count()}
    if sys.platform == "darwin":
        info["model"] = run("/usr/sbin/sysctl -n machdep.cpu.brand_string")
    elif sys.platform == "linux":
        for line in open("/proc/cpuinfo"):
            if line.startswith("model name"):
                info["model"] = line.split(":", 1)[1].strip()
                break
    return info


def get_memory():
    if sys.platform == "darwin":
        total = run("/usr/sbin/sysctl -n hw.memsize")
        if total:
            return {"total_gb": round(int(total) / 1073741824, 1)}
    elif sys.platform == "linux":
        for line in open("/proc/meminfo"):
            if line.startswith("MemTotal"):
                kb = int(line.split()[1])
                return {"total_gb": round(kb / 1048576, 1)}
    return {}


def get_disk():
    st = os.statvfs("/")
    total = st.f_blocks * st.f_frsize
    free = st.f_bavail * st.f_frsize
    used = total - free
    return {
        "total_gb": round(total / 1073741824, 1),
        "used_gb": round(used / 1073741824, 1),
        "free_gb": round(free / 1073741824, 1),
        "pct": round(used / total * 100, 1),
    }


def get_os():
    info = {
        "system": platform.system(),
        "release": platform.release(),
        "version": platform.version(),
        "hostname": socket.gethostname(),
    }
    if sys.platform == "darwin":
        info["macos_version"] = platform.mac_ver()[0]
    return info


def get_uptime():
    if sys.platform == "darwin":
        boot = run("/usr/sbin/sysctl -n kern.boottime")
        if boot:
            import re
            m = re.search(r'sec = (\d+)', boot)
            if m:
                secs = int(datetime.now().timestamp()) - int(m.group(1))
                days, rem = divmod(secs, 86400)
                hours, rem = divmod(rem, 3600)
                mins = rem // 60
                return f"{days}d {hours}h {mins}m"
    elif sys.platform == "linux":
        with open("/proc/uptime") as f:
            secs = float(f.read().split()[0])
            days, rem = divmod(int(secs), 86400)
            hours, rem = divmod(rem, 3600)
            mins = rem // 60
            return f"{days}d {hours}h {mins}m"
    return run("uptime -p") or "unknown"


def get_network():
    ips = []
    try:
        s = socket.socket(socket.AF_INET, socket.SOCK_DGRAM)
        s.connect(("8.8.8.8", 80))
        ips.append(s.getsockname()[0])
        s.close()
    except Exception:
        pass
    return {"local_ips": ips, "hostname": socket.gethostname()}


def cmd_all(args):
    sections = {
        "os": get_os(),
        "cpu": get_cpu(),
        "memory": get_memory(),
        "disk": get_disk(),
        "uptime": get_uptime(),
        "network": get_network(),
        "python": platform.python_version(),
    }
    if args.json:
        print(json.dumps(sections, indent=2))
        return

    os_info = sections["os"]
    cpu = sections["cpu"]
    mem = sections["memory"]
    disk = sections["disk"]

    print(f"  OS:      {os_info['system']} {os_info.get('macos_version', os_info['release'])}")
    print(f"  Host:    {os_info['hostname']}")
    print(f"  Uptime:  {sections['uptime']}")
    print(f"  CPU:     {cpu.get('model', 'unknown')} ({cpu['cores']} cores)")
    print(f"  Memory:  {mem.get('total_gb', '?')} GB")
    print(f"  Disk:    {disk['used_gb']}/{disk['total_gb']} GB ({disk['pct']}%)")
    net = sections["network"]
    if net["local_ips"]:
        print(f"  IP:      {', '.join(net['local_ips'])}")
    print(f"  Python:  {sections['python']}")


def cmd_cpu(args):
    info = get_cpu()
    for k, v in info.items():
        print(f"  {k}: {v}")


def cmd_disk(args):
    d = get_disk()
    bar_len = 30
    filled = int(d["pct"] / 100 * bar_len)
    bar = "█" * filled + "░" * (bar_len - filled)
    print(f"  [{bar}] {d['pct']}%")
    print(f"  Used: {d['used_gb']} GB / {d['total_gb']} GB ({d['free_gb']} GB free)")


def main():
    p = argparse.ArgumentParser(prog="sysctl", description="System information reporter")
    sub = p.add_subparsers(dest="cmd")
    s = sub.add_parser("all", help="Show all system info")
    s.add_argument("--json", action="store_true")
    sub.add_parser("cpu", help="CPU info")
    sub.add_parser("disk", help="Disk usage")
    sub.add_parser("memory", help="Memory info")
    sub.add_parser("uptime", help="System uptime")
    args = p.parse_args()
    if not args.cmd:
        args.cmd = "all"
        args.json = False
    cmds = {"all": cmd_all, "cpu": cmd_cpu, "disk": cmd_disk,
            "memory": lambda a: [print(f"  {k}: {v}") for k, v in get_memory().items()],
            "uptime": lambda a: print(f"  {get_uptime()}")}
    return cmds[args.cmd](args) or 0


if __name__ == "__main__":
    sys.exit(main())
