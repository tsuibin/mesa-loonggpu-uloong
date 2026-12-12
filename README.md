# mesa-loonggpu (ULoong 版)

LG200 / LoongGPU 的 Mesa 图形栈，打包为 **ULoong**（`resolute` / `loong64`）平台可直接安装的 `.deb`。

源码来自 [`tsuibin/mesa-loonggpu`](https://github.com/tsuibin/mesa-loonggpu) 的 `lg200_oss_v2_packed` 分支，
在干净的 ULoong chroot 环境中用 meson + ninja 编译，再用 `dpkg-deb` 打成标准 Debian 包。

本仓库只放 ULoong 二进制包、安装说明与可复现的构建脚本。源码与补丁请见上面的源码仓库。

---

## 1. 包内容

| 包 | 架构 | 说明 |
|---|---|---|
| `mesa-loonggpu_26.3.0~devel-1_loong64.deb` | loong64 | 运行时：Vulkan 1.3 ICD + Gallium loong DRI + EGL/GLX/GBM |
| `mesa-loonggpu-dev_26.3.0~devel-1_loong64.deb` | loong64 | 开发：EGL/GBM/DRI 头文件与 pkgconfig |

运行时包含的关键文件：

- `/usr/lib/loongarch64-linux-gnu/libvulkan_loonggpu.so` — Vulkan 1.3 ICD
- `/usr/lib/loongarch64-linux-gnu/libgallium-26.3.0-devel.so` — Gallium 公共库
- `/usr/lib/loongarch64-linux-gnu/dri/libdril_dri.so` 与 `loonggpu_dri.so` — DRI 驱动
- `/usr/lib/loongarch64-linux-gnu/libEGL_mesa.so*`、`libGLX_mesa.so*`、`libgbm.so*`
- `/usr/lib/loongarch64-linux-gnu/gbm/dri_gbm.so`
- `/usr/share/vulkan/icd.d/loonggpu_icd.loongarch64.json` — Vulkan ICD 清单
- `/usr/share/glvnd/egl_vendor.d/50_mesa.json` — GLVND EGL vendor
- `/usr/share/drirc.d/00-mesa-defaults.conf`

开发包含 `gbm.h`、`gbm_backend_abi.h`、`dri_interface.h`、`eglmesaext.h`、`eglext_angle.h`，以及
`dri.pc`、`gbm.pc`。

依赖由 `Depends` 字段声明（libc6、libstdc++6、libdrm2、libwayland-client0、libxcb 系列、
libxshmfence1、libzstd1、libdisplay-info3 等 24 项），均为 ULoong 官方源内已有包。

---

## 2. 安装

### 2.1 准备 LG200 内核驱动

Vulkan ICD 需要 LG200 内核驱动提供 `/dev/dri` 设备节点。请先安装配套内核模块
（DKMS 源码包见 [`tsuibin/lg200-driver-rpm`](https://github.com/tsuibin/lg200-driver-rpm)，
按 ULoong 环境适配后构建安装），并确认：

```bash
ls -l /dev/dri/card* /dev/dri/renderD*
lsmod | grep loonggpu
```

### 2.2 下载与校验

```bash
wget https://github.com/tsuibin/mesa-loonggpu-uloong/releases/download/v26.3.0-devel-1/mesa-loonggpu_26.3.0~devel-1_loong64.deb
wget https://github.com/tsuibin/mesa-loonggpu-uloong/releases/download/v26.3.0-devel-1/mesa-loonggpu-dev_26.3.0~devel-1_loong64.deb
wget https://raw.githubusercontent.com/tsuibin/mesa-loonggpu-uloong/main/SHA256SUMS.std
sha256sum -c SHA256SUMS.std
```

校验通过后再安装。

### 2.3 安装

```bash
sudo apt install ./mesa-loonggpu_26.3.0~devel-1_loong64.deb
```

`apt install ./<file>` 会自动从 ULoong 源补齐 `Depends`。若已手工 `dpkg -i` 且报依赖缺失：

```bash
sudo dpkg -i mesa-loonggpu_26.3.0~devel-1_loong64.deb
sudo apt -f install
```

开发包按需安装：

```bash
sudo apt install ./mesa-loonggpu-dev_26.3.0~devel-1_loong64.deb
```

### 2.4 验证

确认 ICD 被 Vulkan loader 识别：

```bash
ls -l /usr/share/vulkan/icd.d/loonggpu_icd.loongarch64.json
cat /usr/share/vulkan/icd.d/loonggpu_icd.loongarch64.json
# library_path 应为 /usr/lib/loongarch64-linux-gnu/libvulkan_loonggpu.so
```

安装 `vulkan-tools` 后可列举设备：

```bash
sudo apt install vulkan-tools
vulkaninfo --summary
```

若 `vulkaninfo` 能列出 LG200 设备，说明 ICD 加载成功。

### 2.5 DXVK 兼容开关

该驱动提供 `LOONGGPU_DXVK_COMPAT=1` 环境变量，用于强制开启原版 DXVK 需要、但 LG200 原生
未声明的若干 Vulkan 特性（robustness2、maintenance5/6、multiViewport、nullDescriptor 等）。
运行依赖 DXVK 的程序时设置：

```bash
export LOONGGPU_DXVK_COMPAT=1
```

不设置时这些特性按驱动原生能力暴露；开启后由驱动强制放开，以便原版 DXVK 能够初始化。

### 2.6 卸载

```bash
sudo apt remove mesa-loonggpu-dev mesa-loonggpu
```

---

## 3. 从源码构建

构建环境与脚本均可复现，见 [`docs/BUILD-REPORT.md`](docs/BUILD-REPORT.md) 与 `scripts/`。
概要：

```bash
python3 build-rootfs.py          # 解析 ULoong Packages，下载 .deb，解包成 chroot rootfs
# 在 userns + chroot 中：
meson setup builddir -Dvulkan-drivers=loonggpu -Dgallium-drivers=loong
meson configure builddir --prefix=/usr
ninja -C builddir -j4
DESTDIR=/work/destdir ninja -C builddir install
python3 make_deb.py              # 从 staged install 生成两个 .deb
```

注意：不要用 `LD_PRELOAD` 跑 ninja。早期为解决 `posix_spawn` 报错引入的兼容 shim 会忽略
file actions，导致 `meson --internal exe --capture` 生成的头文件变成 0 字节，编译报
`enum pipe_format` 未声明。环境补齐后 ninja 无需任何 shim。

---

## 4. 构建与验证状态

- 编译：全量 1227/1227 成功；改 `--prefix=/usr` 后增量 1293/1293 成功
- 打包：两个 `.deb` 均 `dpkg-deb --build` 成功，sha256 见 [`SHA256SUMS.std`](SHA256SUMS.std)
- ELF：Machine = LoongArch，Class = ELF64
- 动态依赖：21 个 `DT_NEEDED` 全部解析，24 个 `Depends` 包名均在 ULoong 索引存在
- ICD 清单中的 `library_path` 与包内路径一致

未在 LG200 真实硬件上运行 `vulkaninfo` / DXVK（构建机无该硬件），运行时请以目标机实测为准。

---

## 5. 相关仓库

- 源码：`tsuibin/mesa-loonggpu`（分支 `lg200_oss_v2_packed`）
- 内核驱动 RPM：`tsuibin/lg200-driver-rpm`
- LG200 审计：`tsuibin/lg200-driver-audit`
