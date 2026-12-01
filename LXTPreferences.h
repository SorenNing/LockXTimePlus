#pragma once
#import <Foundation/Foundation.h>
#import <math.h>

static NSString *const LXTPrefsDomain = @"com.ning.lockxtimeplus";
static NSString *const LXTNotifyName = @"com.ning.lockxtimeplus/prefsChanged";
static const char *const LXTNotifyNameUTF8 = "com.ning.lockxtimeplus/prefsChanged";

static inline NSDictionary *LXTDefaults(void) {
    return @{ @"Enabled": @YES, @"StretchX": @1.0, @"StretchY": @1.0 };
}

static inline NSNumber *LXTValidatedValue(NSString *key, id value) {
    if ([key isEqualToString:@"Enabled"]) {
        return [value isKindOfClass:NSNumber.class] ? @([value boolValue]) : @YES;
    }
    if (![key isEqualToString:@"StretchX"] && ![key isEqualToString:@"StretchY"]) return nil;
    double number = [value isKindOfClass:NSNumber.class] ? [value doubleValue] : 1.0;
    if (!isfinite(number)) number = 1.0;
    return @(fmin(3.0, fmax(0.5, number)));
}

static inline NSDictionary *LXTReadPreferences(void) {
    CFPreferencesAppSynchronize((__bridge CFStringRef)LXTPrefsDomain);
    NSMutableDictionary *values = [NSMutableDictionary dictionary];
    for (NSString *key in LXTDefaults()) {
        id value = CFBridgingRelease(CFPreferencesCopyAppValue(
            (__bridge CFStringRef)key, (__bridge CFStringRef)LXTPrefsDomain));
        values[key] = LXTValidatedValue(key, value);
    }
    return values;
}
