# Crux PE13 device guidance

- This checkout owns the single `aosp_crux` product. Stock ABL boots the v1
  `boot.img` with appended SM8150 base DTBs and the Crux overlay in `dtbo`.
  Standalone TWRP owns the physical recovery partition. Do not package the
  vendor Recovery updater or lower the boot image's OS patch level: Keymaster
  uses it to protect existing keys.
- Use `rootdir/etc/fstab.qcom` for the ramdisk, vendor and Recovery. Preserve the
  official by-name partitions, first-stage mounts, FBE and metadata encryption,
  and firmware/persist contracts. The full OTA writes only system, vendor, boot,
  dtbo and vbmeta; it does not format Data or install TWRP or firmware.
- Use the platform ADB daemon and vendor USB setup. On userdebug, USB debugging
  is off by default and enabling it requires normal RSA host authorization.
- Build in the complete pinned PE13 source tree using `lunch aosp_crux-userdebug`
  and `m otapackage`. Preserve the kernel Image/DT/symbol pairing. The maintained
  kernel is `coachpo/kernel_xiaomi_crux` on `thirteen`, selected at
  `kernel/xiaomi/crux-pe-cepheus`; the stock Cepheus reference is
  `f4048f154b512cf9a8b38579956834514af9626e`.
- Both CI and isolated local builds use the standard APK/OTA testkey path.
  Keep local builds out of hosted release inputs. Run
  `python3 tests/test_product_contract.py` in the complete source layout and
  `python3 tests/test_releasetools.py` for the OTA hooks. Build/image checks are
  separate from actual device acceptance.
