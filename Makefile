TARGET := iphone:clang:latest:14.0
ARCHS = arm64 arm64e

include $(THEOS)/makefiles/common.mk
TWEAK_NAME = LockXTimePlus
LockXTimePlus_FILES = Tweak.m
LockXTimePlus_CFLAGS = -fobjc-arc -Wall -Wextra -Werror
LockXTimePlus_FRAMEWORKS = UIKit Foundation QuartzCore
SUBPROJECTS += prefs
include $(THEOS_MAKE_PATH)/tweak.mk
include $(THEOS_MAKE_PATH)/aggregate.mk

# Packaging does not restart SpringBoard. CI uses tools/build_native.py.
