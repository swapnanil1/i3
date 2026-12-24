"""Open the Flameshot picker with the focused i3 window selected."""
import json
import os
import subprocess


def selection(node):
    if node["focused"] and node.get("window"):
        rect = node["rect"]
        return "{width}x{height}+{x}+{y}".format(**rect)
    for child in node["nodes"] + node["floating_nodes"]:
        region = selection(child)
        if region:
            return region
    return None


if __name__ == "__main__":
    region = selection(json.loads(subprocess.check_output(["i3-msg", "-t", "get_tree"])))
    # Empty workspaces and focused split containers get the regular picker.
    args = ["--region", region] if region else []
    os.execlp("flameshot", "flameshot", "gui", *args)
