# Cove Desktop

> **A minimalist, macOS-grade Wayland desktop layer for Arch / CachyOS — built around Niri, unified OS-level GTK4 top-bar popovers, and seamless private-cloud integration with [Cove](https://cove.chatmate.city/).**
>
> 面向 Arch / CachyOS 的极简、macOS 级流畅 Wayland 桌面层：基于 Niri 横向卷轴分屏、全顶栏统一 GTK4 弹出菜单（系统级接管 `dbusmenu` 托盘应用），并与私有云 **[Cove](https://cove.chatmate.city/)** 深度融合。

---

## Screenshots (Real Hardware: Fanless 2017 12" MacBook)

### Unified OS-Level Top-Bar Popovers (Wi-Fi · Cove DBusMenu · Calendar · Sound · Battery)
Every top-bar item opens a consistent, mutually-exclusive GTK4 popover strictly 4px below the `20px` bar — including third-party & first-party `com.canonical.dbusmenu` apps like **[Cove](https://cove.chatmate.city/)** and Viber.

![Unified GTK4 Top-Bar Popovers](./assets/screenshots/unified-popovers.png)

### Native GTK4 Launchpad (`app-grid`)
![Native GTK4 Launchpad](./assets/screenshots/launchpad.png)

### System Settings & [Cove Private Cloud](https://cove.chatmate.city/)
| macOS-Inspired System Settings | [Cove](https://cove.chatmate.city/) — Cross-Platform Private Cloud |
| :---: | :---: |
| ![System Settings](./assets/screenshots/system-settings.png) | ![Cove App](./assets/screenshots/cove-app.png) |

---

## Powered by [Cove](https://cove.chatmate.city/)

**Cove** is a cross-platform lossless transfer, photo/file sync, and iOS-grade notes cloud where **your data stays 100% yours**:
- Official Website: **[https://cove.chatmate.city/](https://cove.chatmate.city/)**
- Desktop & Mobile Releases: **[allinone-web/cove-releases](https://github.com/allinone-web/cove-releases)**

---

## Why Cove Desktop?

Most Linux desktop setups either feel bloated and sluggish on older thin-and-light laptops, or look fragmented with inconsistent cursors, clashing tooltips, and awkward GTK3/Electron tray menus.

**Cove Desktop** is an opinionated, ultra-lightweight desktop layer proven daily on a **fanless 2017 12-inch MacBook (`MacBook10,1`, dual-core i7-7Y75)** running at **~0.6W idle** with zero frame drops:

- **OS-Level Unified Top Bar (`Waybar + GTK4 Popovers`)**:
  - `20px` opaque symmetric top bar, uniform arrow cursor across every module, zero hover-tooltip clutter.
  - Every item (**Wi-Fi, Input Method, Cove, Viber, Clock/Calendar, Sound, Battery**) opens a crisp, mutually-exclusive **GTK4 popover strictly 4px below the bar** — zero background daemon, closes instantly on `Esc` or focus loss.
  - **Universal `com.canonical.dbusmenu` takeover**: Third-party and first-party tray apps (like **Cove** and **Viber**) are rendered natively by the same GTK4 popover engine — eliminating GTK3 pointer-offset menus and double-click quirks.
- **Effortless 6:4 Scrollable Tiling (`Niri`)**:
  - `60%` default window width with single-key `40% ↔ 60%` toggle (`Mod + R`) and instant `100%` maximize (`Mod + F`).
  - Zero resize animation lag (`window-resize { off }`) while keeping silky-smooth horizontal scrolling.
- **Private Cloud First (`Cove` Ready)**:
  - Designed to treat your self-hosted **Cove** cloud (photos, files, logs, services) as a first-class OS citizen — just like iCloud on macOS, except 100% under your own control.
- **Optional Hardware Tuning Profiles (`hardware/`)**:
  - Generic desktop configs stay hardware-agnostic; optional profiles (such as `hardware/macbook10-1/`) auto-detect DMI model and apply verified thermal/power/suspend fixes.

---

## Quick Start (Arch / CachyOS)

```bash
git clone https://github.com/allinone-web/cove-desktop.git
cd cove-desktop
./install.sh --dry-run   # preview changes safely
./install.sh             # deploy configs (automatically backs up existing ~/.config files)
```

---

## Repository Layout

```text
cove-desktop/
├── core/                     # Hardware-agnostic desktop layer (Niri, Waybar, GTK4 popovers, Fuzzel, Mako, Alacritty)
│   ├── niri/config.kdl
│   ├── waybar/
│   │   ├── config.jsonc
│   │   ├── style.css
│   │   └── scripts/          # bar-popover.py, wifi-menu.py, fcitx-im.sh, sni-status.sh
│   ├── fuzzel/
│   ├── mako/
│   ├── alacritty/
│   ├── gtk-3.0/
│   └── gtk-4.0/
├── hardware/                 # Optional model-specific profiles (auto-detected via DMI)
│   └── macbook10-1/          # 2017 12" MacBook (PL1 7.5W / TCC 85°C RAPL + Apple NVMe D3cold suspend fix)
└── install.sh                # Safe Arch / CachyOS installer with backup & --dry-run
```

---

## Scope & Support Boundaries (Opinionated by Design)

To keep Cove Desktop fast, reliable, and sustainable:
1. **Supported Base**: Arch Linux / CachyOS on **Wayland** with **Intel / AMD** GPUs.
2. **Not Supported**: Legacy X11, Debian/Ubuntu old-package backports, or proprietary NVIDIA quirks.
3. **Minimalist Philosophy**: No bloated widgets, no icon spam, no endless theme-picker bloat. Clean defaults that just work.

---

## Roadmap

- [x] **v0.1**: Hardware-agnostic `core/` desktop layer + unified GTK4 `bar-popover.py` (Input / Sound / Battery / Calendar / universal `dbusmenu` takeover) + `install.sh` + `MacBook10,1` profile.
- [ ] **v0.2**: Arch native `PKGBUILD` (`cove-desktop.pkg.tar.zst`) for atomic `pacman -U` upgrades & clean `pacman -Rns` removal.
- [ ] **v0.3**: Bundled lightweight `System Settings` & native GTK4 `Launchpad` (`app-grid`).
- [ ] **v1.0**: **Cove Linux Live ISO** (`archiso` + Btrfs/Snapper/Limine 3-second rollback) built automatically via GitHub Actions.

---

## License

MIT License — see [LICENSE](./LICENSE).
