#!/usr/bin/env bash
# Link the integration into the Home Assistant devcontainer's config directory.
#
# Requires the devcontainer to bind mount this repository at
# /workspaces/gree-infrared-ha, so the symlink resolves inside the container. Edits on
# the host are then live; Home Assistant still needs a restart to pick up
# changed Python.
set -euo pipefail

DEST="${HA_CORE:-$HOME/projects/ha-core}/config/custom_components"

mkdir -p "$DEST"
rm -rf "${DEST:?}/gree_infrared"
ln -s /workspaces/gree-infrared-ha/custom_components/gree_infrared "$DEST/gree_infrared"
echo "linked $DEST/gree_infrared -> /workspaces/gree-infrared-ha/custom_components/gree_infrared"
