# mesa-loonggpu ULoong (.deb) 构建报告

日期：2026-12-12
构建方式：本地 chroot ULoong 干净环境（用户命名空间，非 root  daemon）

## 1. 环境

- 源码：`mesa-loonggpu` 分支 `lg200_oss_v2_packed`（release tag `lg200_oss_v2_packed-2026-12-11`，
  tarball sha256 `c13efe862e03f25283a968a64a151eb8e4b7568c9798ba2e704579a5bf014841`）
- chroot rootfs：`~/uloong-chroot/root`（ULoong `resolute/main/binary-loong64` 依赖闭包，
  `build-rootfs.py` 解析 `Packages` 递归展开 `Depends/Pre-Depends`，ar+zstd/xz 解包）
- 架构：`loong64`（ELF Machine = LoongArch，Class = ELF64）
- 工具链：gcc/g++ 15.2.0，meson 1.10.1，ninja 1.11.1，python 3.14.4，bison 3.8.2，flex 2.6.4

## 2. 配置

```
meson setup builddir -Dvulkan-drivers=loonggpu -Dgallium-drivers=loong
meson configure builddir --prefix=/usr
libdir = lib/loongarch64-linux-gnu
```

meson 配置摘要（原始输出见 `meson-log.txt`）：

```
Vulkan
  Drivers   : loonggpu
  Platforms : x11 wayland surfaceless drm xcb
  ICD dir   : share/vulkan/icd.d
Gallium
  Enabled   : YES
  Drivers   : loong
  Platforms : x11 wayland surfaceless drm xcb
Subprojects
  llvm      : NO   (未找到 llvm.wrap；本构建路径不需要)
```

`--prefix=/usr` 使 ICD json 的 library_path 指向
`/usr/lib/loongarch64-linux-gnu/libvulkan_loonggpu.so`。

## 3. 构建过程与证据

| 阶段 | 结果 |
|---|---|
| 首轮 meson setup | 依次补齐 bison/byacc、libwayland-egl-backend-dev、libxcb-glx0-dev、libxxf86vm-dev 等缺失依赖 |
| 首轮 ninja（带 LD_PRELOAD 兼容 shim） | 69/1293 失败：`enum pipe_format` 未声明 |
| 根因 | `LD_PRELOAD` 的 posix_spawn 替换未处理 file actions，导致 `meson --internal exe --capture` 捕获为空；5 个生成文件为 0 字节：`u_format_gen.h`、`u_format_pack.h`、`u_format_table.c`、`format_srgb.c`、`shader_stats.h` |
| 修复 | 删除 5 个空文件，**不用** LD_PRELOAD 由 ninja 重新生成：124071 / 201362 / 1998845 / 10265 / 53200 字节 |
| 全量编译（无 LD_PRELOAD） | `ninja-111 -C builddir -j4`，EXIT=0，1227/1227，耗时 6m51s |
| prefix 改为 /usr 后增量重建 | EXIT=0，1293/1293 |
| DESTDIR 暂存安装 | EXIT=0，25 个文件 |
| 打包 | `dpkg-deb --build`，两个包 EXIT=0 |

关键结论：**LD_PRELOAD 兼容 shim 最终不需要**。早期 posix_spawn 失败与 chroot 环境未就绪有关；
环境补齐后 ninja 可直接在 userns+chroot 中工作。保留 shim 反而破坏 meson 的 stdout 捕获。

## 4. 产物

```
mesa-loonggpu_26.3.0~devel-1_loong64.deb       44304486 bytes
  sha256 e293959c8bad2ac9f744eea90910d6b8009ce7826f04a05f27cae126e3576920
mesa-loonggpu-dev_26.3.0~devel-1_loong64.deb       28294 bytes
  sha256 05fb3eb2d9fa4ee469c1fe92e5082e574e35423f41cbfff8bb738709dd0fa3d3
```

`sha256sum -c SHA256SUMS.std`：两个包均 OK。

`dpkg-deb -c` 确认运行时包包含：

- `libvulkan_loonggpu.so`（72,191,568 B，Vulkan 1.3 ICD）
- `libgallium-26.3.0-devel.so`（119,856,088 B）
- `dri/libdril_dri.so` + `dri/loonggpu_dri.so`（软链）
- `libEGL_mesa.so*`、`libGLX_mesa.so*`、`libgbm.so*`、`gbm/dri_gbm.so`
- `share/vulkan/icd.d/loonggpu_icd.loongarch64.json`
- `share/glvnd/egl_vendor.d/50_mesa.json`、`share/drirc.d/00-mesa-defaults.conf`

开发包包含 EGL/GBM/DRI 头文件与 `dri.pc`、`gbm.pc`。

## 5. 验证

- ELF：`readelf -h libvulkan_loonggpu.so` → Class ELF64 / Type DYN / Machine LoongArch。
- 依赖：`readelf -d` 提取 21 个 `DT_NEEDED`，在 rootfs 中逐一解析 → **ALL_RESOLVED**（含
  libc/libstdc++/libdrm/libwayland-client/libxcb 系列/libxshmfence/libzstd/libdisplay-info 等）。
- `Depends` 字段按 `DT_NEEDED` 映射到 ULoong 包名，24 个包名均在 ULoong `Packages` 索引中存在。
- ICD json 的 `library_path` 与包内文件路径一致，且文件存在。

## 6. 未覆盖 / 边界

- 本机没有 LG200 硬件，未做真实 Vulkan 运行时验证（`vulkaninfo` / DXVK 均未运行）。
- 本包只验证到"可构建、可打包、符号依赖闭合、元数据自洽"级别。
- 未在 ULoong 目标机上做 `dpkg -i` 安装测试（rootfs 为解包式，无 dpkg status 数据库）。
