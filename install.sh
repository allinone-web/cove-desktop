#!/usr/bin/env bash
# Cove Desktop Installer for Arch Linux / CachyOS
set -euo pipefail

REPO_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
DRY_RUN=0
SKIP_PKGS=0

for arg in "$@"; do
  case "$arg" in
    --dry-run) DRY_RUN=1 ;;
    --skip-pkgs) SKIP_PKGS=1 ;;
    -h|--help)
      echo "Usage: ./install.sh [--dry-run] [--skip-pkgs]"
      exit 0
      ;;
    *)
      echo "Unknown option: $arg" >&2
      exit 1
      ;;
  esac
done

run() {
  if [[ "$DRY_RUN" -eq 1 ]]; then
    echo "[dry-run] $*"
  else
    "$@"
  fi
}

if [[ ! -f /etc/arch-release ]]; then
  echo "ERROR: Cove Desktop targets Arch Linux / CachyOS only." >&2
  exit 1
fi

PKGS=(
  niri waybar fuzzel mako swaybg swaylock alacritty
  python-gobject gtk4 networkmanager wireplumber
  fcitx5 fcitx5-gtk fcitx5-qt
)

if [[ "$SKIP_PKGS" -eq 0 ]]; then
  echo "==> Installing required packages via pacman..."
  run sudo pacman -S --needed --noconfirm "${PKGS[@]}"
fi

BACKUP_DIR="$HOME/.config/cove-desktop-backup-$(date +%Y%m%d-%H%M%S)"
echo "==> Deploying core desktop configs (backups in $BACKUP_DIR if existing)..."

deploy_dir() {
  local src="$1"
  local dst="$2"
  if [[ -e "$dst" ]]; then
    run mkdir -p "$BACKUP_DIR"
    run cp -a "$dst" "$BACKUP_DIR/"
  fi
  run mkdir -p "$dst"
  run cp -a "$src/." "$dst/"
}

deploy_dir "$REPO_DIR/core/waybar"    "$HOME/.config/waybar"
deploy_dir "$REPO_DIR/core/fuzzel"    "$HOME/.config/fuzzel"
deploy_dir "$REPO_DIR/core/mako"      "$HOME/.config/mako"
deploy_dir "$REPO_DIR/core/gtk-3.0"   "$HOME/.config/gtk-3.0"
deploy_dir "$REPO_DIR/core/gtk-4.0"   "$HOME/.config/gtk-4.0"
deploy_dir "$REPO_DIR/core/alacritty" "$HOME/.config/alacritty"

# Deploy Niri config with $HOME substitution
if [[ -e "$HOME/.config/niri/config.kdl" ]]; then
  run mkdir -p "$BACKUP_DIR"
  run cp -a "$HOME/.config/niri/config.kdl" "$BACKUP_DIR/niri-config.kdl"
fi
run mkdir -p "$HOME/.config/niri"
if [[ "$DRY_RUN" -eq 1 ]]; then
  echo "[dry-run] render core/niri/config.kdl -> $HOME/.config/niri/config.kdl"
else
  sed "s|__HOME__|$HOME|g" "$REPO_DIR/core/niri/config.kdl" > "$HOME/.config/niri/config.kdl"
fi

run chmod +x "$HOME/.config/waybar/scripts/"*.py "$HOME/.config/waybar/scripts/"*.sh

# Detect optional hardware profile
PRODUCT="$(cat /sys/class/dmi/id/product_name 2>/dev/null || true)"
if [[ "$PRODUCT" == "MacBook10,1" ]]; then
  echo "==> Detected MacBook10,1 (2017 12-inch MacBook)."
  echo "    Optional hardware profile available in: hardware/macbook10-1/"
  echo "    See hardware/macbook10-1/README.md to install RAPL/TCC & NVMe D3cold fixes."
fi

echo "==> Done! Log out and select 'Niri' (or reload Niri/Waybar) to start Cove Desktop."
