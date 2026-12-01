"""Evaluate actual Crux product/device/board inputs using host make."""

import json
from pathlib import Path
import shutil
import subprocess
import sys
import tempfile
import unittest


DEVICE = Path(__file__).absolute().parents[1]
ANDROID = DEVICE.parents[2]
PRODUCT = "aosp_crux"
VARIANTS = ("user", "userdebug", "eng")
VARIABLES = (
    "PRODUCT_MAKEFILES", "COMMON_LUNCH_CHOICES", "PRODUCT_NAME", "PRODUCT_DEVICE",
    "PRODUCT_BRAND", "PRODUCT_MODEL", "PRODUCT_MANUFACTURER", "TARGET_USES_AOSP_RECOVERY",
    "TARGET_KERNEL_SOURCE", "TARGET_KERNEL_CONFIG", "BOARD_BOOT_HEADER_VERSION",
    "BOARD_MKBOOTIMG_ARGS", "BOARD_KERNEL_CMDLINE",
    "BOARD_KERNEL_SEPARATED_DTBO", "BOARD_INCLUDE_RECOVERY_DTBO",
    "BOARD_USES_FULL_RECOVERY_IMAGE", "BOARD_PREBUILT_DTBOIMAGE",
    "BOARD_PREBUILT_RECOVERY_DTBOIMAGE", "TARGET_KERNEL_DTBO",
    "BOARD_BOOTIMAGE_PARTITION_SIZE", "BOARD_RECOVERYIMAGE_PARTITION_SIZE",
    "BOARD_CACHEIMAGE_PARTITION_SIZE", "BOARD_DTBOIMG_PARTITION_SIZE",
    "BOARD_VBMETAIMAGE_PARTITION_SIZE", "BOARD_SYSTEMIMAGE_PARTITION_SIZE",
    "BOARD_VENDORIMAGE_PARTITION_SIZE", "PRODUCT_BUILD_USERDATA_IMAGE",
    "BOARD_USERDATAIMAGE_PARTITION_SIZE", "BOARD_SUPER_PARTITION_SIZE",
    "AB_OTA_UPDATER", "BOARD_AVB_MAKE_VBMETA_IMAGE_ARGS", "BOARD_USES_METADATA_PARTITION",
    "TARGET_OTA_ASSERT_DEVICE", "TARGET_RELEASETOOLS_EXTENSIONS",
    "TARGET_RECOVERY_FSTAB", "PRODUCT_COPY_FILES", "PRODUCT_PACKAGES",
    "PRODUCT_VENDOR_PROPERTIES", "PRODUCT_SYSTEM_DEFAULT_PROPERTIES",
)


def evaluate_contract(variant):
    make = shutil.which("make")
    if not make:
        raise unittest.SkipTest("Host make is required")
    with tempfile.TemporaryDirectory(prefix="crux-product-") as temporary:
        root = Path(temporary)
        for relative, source in (
            ("device/xiaomi/crux", DEVICE),
            ("vendor/xiaomi/crux", ANDROID / "vendor/xiaomi/crux"),
            ("vendor/aosp", ANDROID / "vendor/aosp"),
            ("kernel/xiaomi/crux-pe-cepheus", ANDROID / "kernel/xiaomi/crux-pe-cepheus"),
        ):
            target = root / relative
            target.parent.mkdir(parents=True, exist_ok=True)
            target.symlink_to(source, target_is_directory=source.is_dir())
        policy = root / "device/qcom/sepolicy_vndr-legacy-um/SEPolicy.mk"
        policy.parent.mkdir(parents=True)
        policy.write_text("")
        harness = root / "contract.mk"
        # Evaluate local inheritance only. Other platform products and merged
        # policy remain image-check boundaries.
        harness.write_text(
            "inherit-product = $(if $(filter device/xiaomi/crux/%,$(1)),$(eval include $(1)))\n"
            "SRC_TARGET_DIR := build/make/target\n"
            "LOCAL_DIR := device/xiaomi/crux\nLOCAL_PATH := device/xiaomi/crux\n"
            "TARGET_COPY_OUT_SYSTEM := system\nTARGET_COPY_OUT_SYSTEM_EXT := system_ext\n"
            "TARGET_COPY_OUT_VENDOR := vendor\nTARGET_COPY_OUT_PRODUCT := product\n"
            "TARGET_COPY_OUT_RAMDISK := root\nTARGET_COPY_OUT_RECOVERY := recovery\n"
            "TARGET_DEVICE_DIR := device/xiaomi/crux\n"
            "TARGET_OUT_INTERMEDIATES := out/target/product/crux/obj\n"
            "OUT_DIR := out\nHOST_PREBUILT_TAG := linux-x86\n"
            "include device/xiaomi/crux/AndroidProducts.mk\n"
            f"include device/xiaomi/crux/{PRODUCT}.mk\n"
            "include device/xiaomi/crux/BoardConfig.mk\n"
            "include vendor/aosp/config/BoardConfigKernel.mk\n"
            "include vendor/aosp/config/common.mk\n" +
            "\n".join(f"$(info {key}=$({key}))" for key in VARIABLES) +
            "\n.PHONY: check\ncheck:\n\t@:\n")
        result = subprocess.run(
            [make, "--no-print-directory", "-f", str(harness), "check",
             f"TARGET_PRODUCT={PRODUCT}", f"TARGET_BUILD_VARIANT={variant}"],
            cwd=root, text=True, capture_output=True)
        if result.returncode:
            raise AssertionError(f"make exit {result.returncode}:\n{result.stdout}{result.stderr}")
        return dict(line.split("=", 1) for line in result.stdout.splitlines() if "=" in line)


def read_fstab(relative):
    entries = {}
    for line in (ANDROID / relative).read_text().splitlines():
        fields = line.split("#", 1)[0].split()
        if fields:
            if len(fields) != 5:
                raise AssertionError(f"Invalid fstab entry: {line}")
            source, mount, kind, options, flags = fields
            if mount in entries:
                raise AssertionError(f"Duplicate mount point: {mount}")
            entries[mount] = (source, kind, set(options.split(",")), set(flags.split(",")))
    return entries


class ProductContractTest(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.contracts = {variant: evaluate_contract(variant) for variant in VARIANTS}

    def test_identity_boot_and_static_image_contract(self):
        common = {
            "PRODUCT_DEVICE": "crux", "PRODUCT_BRAND": "Xiaomi",
            "PRODUCT_MODEL": "Mi9 Pro 5G", "PRODUCT_MANUFACTURER": "Xiaomi",
            "TARGET_USES_AOSP_RECOVERY": "true",
            "TARGET_KERNEL_SOURCE": "kernel/xiaomi/crux-pe-cepheus",
            "TARGET_KERNEL_CONFIG": "crux_defconfig", "BOARD_BOOT_HEADER_VERSION": "1",
            "BOARD_BOOTIMAGE_PARTITION_SIZE": "134217728",
            "BOARD_DTBOIMG_PARTITION_SIZE": "33554432",
            "BOARD_VBMETAIMAGE_PARTITION_SIZE": "131072",
            "PRODUCT_BUILD_USERDATA_IMAGE": "false", "BOARD_USERDATAIMAGE_PARTITION_SIZE": "",
            "BOARD_SUPER_PARTITION_SIZE": "", "BOARD_USES_METADATA_PARTITION": "true",
            "BOARD_RECOVERYIMAGE_PARTITION_SIZE": "134217728",
            "BOARD_CACHEIMAGE_PARTITION_SIZE": "402653184",
            "BOARD_SYSTEMIMAGE_PARTITION_SIZE": "4831838208",
            "BOARD_VENDORIMAGE_PARTITION_SIZE": "2147483648",
        }
        for variant, values in self.contracts.items():
            with self.subTest(variant=variant):
                for key, expected in common.items():
                    self.assertEqual(values[key], expected, key)
                self.assertEqual(values["PRODUCT_NAME"], PRODUCT)
                self.assertIn("--header_version 1", values["BOARD_MKBOOTIMG_ARGS"])
                self.assertIn("--flags 3", values["BOARD_AVB_MAKE_VBMETA_IMAGE_ARGS"])
                self.assertNotEqual(values["AB_OTA_UPDATER"], "true")
                self.assertEqual(values["PRODUCT_MAKEFILES"].split(),
                                 [f"device/xiaomi/crux/{PRODUCT}.mk"])
                self.assertEqual(values["COMMON_LUNCH_CHOICES"].split(),
                                 [f"{PRODUCT}-{kind}" for kind in VARIANTS])
                self.assertEqual(values["TARGET_OTA_ASSERT_DEVICE"], "crux")
                self.assertEqual(values["TARGET_RELEASETOOLS_EXTENSIONS"], "device/xiaomi/crux")

    def test_recovery_image_contract(self):
        for variant, values in self.contracts.items():
            with self.subTest(variant=variant):
                self.assertEqual(values["BOARD_KERNEL_SEPARATED_DTBO"], "true")
                for key in ("BOARD_INCLUDE_RECOVERY_DTBO", "BOARD_USES_FULL_RECOVERY_IMAGE"):
                    self.assertEqual(values[key], "")
                self.assertEqual(values["BOARD_PREBUILT_RECOVERY_DTBOIMAGE"], "")
                self.assertEqual(values["BOARD_PREBUILT_DTBOIMAGE"],
                                 "out/target/product/crux/obj/DTBO_OBJ/arch/arm64/boot/dtbo.img")
                self.assertEqual(values["TARGET_KERNEL_DTBO"], "dtbo.img")
                # Runtime must not overwrite the standalone TWRP image.
                self.assertNotIn("applypatch", values["PRODUCT_PACKAGES"].split())
                self.assertEqual([prop for prop in values["PRODUCT_SYSTEM_DEFAULT_PROPERTIES"].split()
                                  if prop.startswith("persist.sys.recovery_update=")], [])

    def test_fstab_and_standard_adb(self):
        official = "device/xiaomi/crux/rootdir/etc/fstab.qcom"
        for variant, values in self.contracts.items():
            with self.subTest(variant=variant):
                copies = values["PRODUCT_COPY_FILES"].split()
                self.assertEqual({copy for copy in copies if "/fstab." in copy},
                                 {f"{official}:vendor/etc/fstab.qcom", f"{official}:root/fstab.qcom"})
                self.assertEqual(values["TARGET_RECOVERY_FSTAB"], official)
                self.assertNotIn("adbd_crux", values["PRODUCT_PACKAGES"].split())
                self.assertFalse(any("init.crux-development-adb.rc" in copy for copy in copies))
                self.assertNotIn("ro.vendor.crux.early_adb=", values["PRODUCT_VENDOR_PROPERTIES"])
                self.assertNotIn("androidboot.fstab_suffix=crux_uboot", values["BOARD_KERNEL_CMDLINE"])
                adb = [prop for prop in values["PRODUCT_SYSTEM_DEFAULT_PROPERTIES"].split()
                       if prop.startswith(("ro.adb.secure", "persist.sys.usb.config="))]
                expected = ("0", "adb") if variant == "eng" else ("1", "none")
                self.assertEqual(adb, [f"ro.adb.secure={expected[0]}",
                                       f"persist.sys.usb.config={expected[1]}"])
        self.assertIn("\non boot\n", (DEVICE / "rootdir/etc/init.qcom.usb.rc").read_text())

    def test_cmdline_excludes_development_settings(self):
        common = {"androidboot.hardware=qcom", "androidboot.memcg=1",
                  "androidboot.usbcontroller=a600000.dwc3", "service_locator.enable=1",
                  "swiotlb=2048", "loop.max_part=7",
                  "androidboot.boot_devices=soc/1d84000.ufshc"}
        development = {"console=ttyMSM0,115200n8", "earlycon=msm_geni_serial,0xa90000",
                       "androidboot.console=ttyMSM0", "lpm_levels.sleep_disabled=1",
                       "video=vfb:640x400,bpp=32,memsize=3072000", "msm_rtb.filter=0x237",
                       "androidboot.init_fatal_reboot_target=bootloader",
                       "androidboot.fstab_suffix=crux_uboot", "kpti=off"}
        for variant, values in self.contracts.items():
            with self.subTest(variant=variant):
                cmdline = set(values["BOARD_KERNEL_CMDLINE"].split())
                self.assertTrue(common <= cmdline)
                self.assertFalse(development & cmdline)

    def test_blank_userdata_initialization_contract(self):
        for variant, values in self.contracts.items():
            with self.subTest(variant=variant):
                entries = read_fstab(values["TARGET_RECOVERY_FSTAB"])
                # Recovery raw-wipes metadata-encrypted data; init must format blank data.
                self.assertTrue("formattable" in entries["/data"][3])

    def test_selected_fstab_preserves_encryption_firmware_and_recovery_contracts(self):
        for variant, values in self.contracts.items():
            entries = read_fstab(values["TARGET_RECOVERY_FSTAB"])
            with self.subTest(variant=variant):
                self.assertFalse(any(source.rsplit("/", 1)[-1] in
                                     {"pesystem", "pevendor", "pemetadata", "peuserdata"}
                                     for source, *_ in entries.values()))
                for mount, partition in (("/system", "system"), ("/vendor", "vendor"),
                                         ("/metadata", "metadata"), ("/data", "userdata")):
                    source, kind, options, flags = entries[mount]
                    self.assertEqual(source.rsplit("/", 1)[-1], partition)
                    self.assertEqual(kind, "ext4")
                    if mount in ("/system", "/vendor"):
                        self.assertIn("ro", options)
                    if mount != "/data":
                        self.assertIn("first_stage_mount", flags)
                self.assertTrue({"check", "formattable"} <= entries["/metadata"][3])
                self.assertIn("inlinecrypt", entries["/data"][2])
                self.assertEqual({flag for flag in entries["/data"][3]
                                  if flag.startswith("fileencryption=")},
                                 {"fileencryption=ice::v2"})
                self.assertTrue({"latemount", "wait", "check",
                                 "keydirectory=/metadata/vold/metadata_encryption", "quota",
                                 "reservedsize=128M"} <= entries["/data"][3])
                for mount, partition in (("/vendor/firmware_mnt", "modem"),
                                         ("/vendor/dsp", "dsp"),
                                         ("/vendor/bt_firmware", "bluetooth")):
                    self.assertEqual(entries[mount][0].rsplit("/", 1)[-1], partition)
                    self.assertIn("ro", entries[mount][2])
                self.assertEqual(entries["/mnt/vendor/persist"][0].rsplit("/", 1)[-1], "persist")
                # The OTA writes /boot; reboot recovery needs the shared BCB.
                for mount, kind in (("/boot", "emmc"), ("/recovery", "emmc"),
                                    ("/misc", "emmc"), ("/cache", "ext4")):
                    self.assertEqual(entries[mount][0].rsplit("/", 1)[-1], mount[1:])
                    self.assertEqual(entries[mount][1], kind)


if __name__ == "__main__":
    if sys.argv[1:] == ["--dump-contracts"]:
        for variant in VARIANTS:
            values = evaluate_contract(variant)
            copies = values.pop("PRODUCT_COPY_FILES").split()
            packages = values.pop("PRODUCT_PACKAGES").split()
            values["FSTAB_COPY_FILES"] = [copy for copy in copies if "/fstab." in copy]
            values["DEVELOPMENT_ADB_INIT_FILES"] = [copy for copy in copies
                                                  if "init.crux-development-adb.rc" in copy]
            values["ADBD_CRUX_PACKAGED"] = "adbd_crux" in packages
            values["APPLYPATCH_PACKAGED"] = "applypatch" in packages
            print(json.dumps({"product": PRODUCT, "variant": variant, "values": values},
                             indent=2, sort_keys=True))
    else:
        unittest.main()
