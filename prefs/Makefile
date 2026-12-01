TARGET := iphone:clang:latest:14.0
ARCHS = arm64 arm64e

include $(THEOS)/makefiles/common.mk

BUNDLE_NAME = LockXTimePlusPrefs
LockXTimePlusPrefs_FILES = LXTRootListController.m
LockXTimePlusPrefs_RESOURCE_FILES = Resources/Root.plist Resources/Icon.png Resources/Icon@2x.png Resources/Icon@3x.png
LockXTimePlusPrefs_INSTALL_PATH = /Library/PreferenceBundles
LockXTimePlusPrefs_FRAMEWORKS = UIKit
LockXTimePlusPrefs_PRIVATE_FRAMEWORKS = Preferences

include $(THEOS_MAKE_PATH)/bundle.mk
