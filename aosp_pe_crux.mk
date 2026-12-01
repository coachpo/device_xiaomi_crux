#
# SPDX-License-Identifier: Apache-2.0
#

# Stock-ABL product: ABL boots this boot.img from the official boot partition,
# the system/vendor/userdata/metadata partitions are the official ones, and a
# standalone TWRP in recovery installs the standard non-A/B OTA package.
# It never packages the vendor Recovery updater (applypatch), which would
# replace that TWRP with the PE Recovery on the first boot.
$(call inherit-product, device/xiaomi/crux/aosp_crux.mk)

PRODUCT_NAME := aosp_pe_crux
PRODUCT_DEVICE := crux
