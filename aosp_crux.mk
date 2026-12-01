#
# Copyright (C) 2020 The LineageOS Project
#
# Licensed under the Apache License, Version 2.0 (the "License");
# you may not use this file except in compliance with the License.
# You may obtain a copy of the License at
#
#      http://www.apache.org/licenses/LICENSE-2.0
#
# Unless required by applicable law or agreed to in writing, software
# distributed under the License is distributed on an "AS IS" BASIS,
# WITHOUT WARRANTIES OR CONDITIONS OF ANY KIND, either express or implied.
# See the License for the specific language governing permissions and
# limitations under the License.
#

# Inherit from those products. Most specific first.
$(call inherit-product, $(SRC_TARGET_DIR)/product/core_64_bit.mk)
$(call inherit-product, $(SRC_TARGET_DIR)/product/full_base_telephony.mk)

# Inherit from crux device
$(call inherit-product, device/xiaomi/crux/device.mk)

# Inherit some common PE stuff.
$(call inherit-product, vendor/aosp/config/common_full_phone.mk)
TARGET_SUPPORTS_QUICK_TAP := true

# Boot animation
TARGET_BOOT_ANIMATION_RES := 1080

# Device identifier
PRODUCT_NAME := aosp_crux
PRODUCT_DEVICE := crux
PRODUCT_BRAND := Xiaomi
PRODUCT_MODEL := Mi9 Pro 5G
PRODUCT_MANUFACTURER := Xiaomi

# Stock ABL boots the ROM from the official boot partition. Standalone TWRP
# in recovery installs the non-A/B OTA. Do not ship the vendor Recovery updater:
# it would replace TWRP on first boot.
TARGET_USES_AOSP_RECOVERY := true

# Crux has multiple storage capacities. TWRP formats the actual
# userdata partition, so no fixed-size donor userdata image is built.
PRODUCT_BUILD_USERDATA_IMAGE := false
