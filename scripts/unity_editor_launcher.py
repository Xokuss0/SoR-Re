#!/usr/bin/env python3
"""Shared isolated Unity Editor launcher for batchmode runs.

Every Editor launch uses a temporary XDG_CONFIG_HOME seeded only with the
Unity license/editor directory, so project Editor prefs cannot overwrite the
live game prefs at ~/.config/unity3d/Streets of Rogue/Streets of Rogue/prefs.
Temporary config trees are removed with settle/recheck retries because Unity
helper processes can briefly recreate their log directory after Editor exit.
"""
import os
import shutil
import signal
import subprocess
import tempfile
import time


def kill_group(proc, sig):
    try:
        os.killpg(proc.pid, sig)
    except (ProcessLookupError, PermissionError):
        pass


def remove_temp_tree(path, attempts=12, delay=0.5):
    """Remove a temporary tree and confirm no helper process recreates it."""
    for _ in range(attempts):
        if os.path.lexists(path):
            try:
                if os.path.islink(path) or os.path.isfile(path):
                    os.unlink(path)
                else:
                    shutil.rmtree(path)
            except Exception:
                pass
        # Unity's licensing helper can briefly recreate its log directory
        # after Editor exit; wait, then remove again if it reappeared.
        time.sleep(delay)
        if not os.path.lexists(path):
            return True
    return not os.path.lexists(path)


def run_editor(editor, project_path, log_path, timeout, method=None,
               extra_args=None, nographics=False, note=None):
    """Run one batchmode Editor session with isolated config and cleanup."""
    os.makedirs(os.path.dirname(log_path), exist_ok=True)
    if os.path.exists(log_path):
        os.remove(log_path)
    cmd = [editor, "-batchmode"]
    if nographics:
        cmd.append("-nographics")
    cmd.extend(["-projectPath", project_path])
    if method:
        cmd.extend(["-executeMethod", method])
    if extra_args:
        cmd.extend(list(extra_args))
    cmd.extend(["-logFile", log_path, "-quit"])

    temp_config = tempfile.mkdtemp(prefix="sor-unity-editor-config-")
    env = os.environ.copy()
    env["XDG_CONFIG_HOME"] = temp_config
    t0 = time.time()
    timed_out = False
    try:
        os.makedirs(os.path.join(temp_config, "unity3d"), exist_ok=True)
        real_unity_cfg = os.path.join(os.path.expanduser("~"), ".config", "unity3d", "Unity")
        if os.path.isdir(real_unity_cfg):
            os.symlink(real_unity_cfg, os.path.join(temp_config, "unity3d", "Unity"))
        # Do not use PIPE: Unity helper processes can hold inherited stdout open.
        proc = subprocess.Popen(cmd, env=env, stdin=subprocess.DEVNULL,
                                stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL,
                                start_new_session=True)
        try:
            rc = proc.wait(timeout=timeout)
        except subprocess.TimeoutExpired:
            timed_out = True
            rc = 124
            kill_group(proc, signal.SIGTERM)
            try:
                proc.wait(timeout=10)
            except subprocess.TimeoutExpired:
                kill_group(proc, signal.SIGKILL)
                proc.wait()
        finally:
            kill_group(proc, signal.SIGTERM)
    finally:
        cleanup_ok = remove_temp_tree(temp_config)

    if note is None:
        if nographics:
            note = ("cached reopen batchmode with -nographics; temp XDG_CONFIG_HOME "
                    "protects live game prefs")
        else:
            note = ("batchmode without -nographics to avoid UUM-142569 Linux "
                    "custom-default-cursor Xcursor crash; temp XDG_CONFIG_HOME "
                    "protects live game prefs")
    return {
        "cmd": cmd,
        "exit_code": rc,
        "elapsed_sec": round(time.time() - t0, 2),
        "timed_out": timed_out,
        "nographics": bool(nographics),
        "xdg_config_isolated": True,
        "xdg_config_cleanup_ok": cleanup_ok,
        "display": os.environ.get("DISPLAY"),
        "wayland_display": os.environ.get("WAYLAND_DISPLAY"),
        "note": note,
    }
