#import "LXTRootListController.h"
#import <Preferences/PSSpecifier.h>
#import <notify.h>
#import "../LXTPreferences.h"

// PSListController keeps its specifiers in a private ivar. Referencing it directly
// emits an _OBJC_IVAR_$_PSListController._specifiers symbol that the private
// Preferences framework does not export, so the preference bundle fails to link.
// KVC reaches the same storage without a link-time ivar symbol.
@implementation LXTRootListController

- (NSMutableArray *)specifiers {
    NSMutableArray *cached = [self valueForKey:@"_specifiers"];
    if (!cached) {
        cached = [self loadSpecifiersFromPlistName:@"Root" target:self];
        [self setValue:cached forKey:@"_specifiers"];
    }
    return cached;
}

- (void)reloadSpecifiers {
    [self setValue:nil forKey:@"_specifiers"];
    [super reloadSpecifiers];
}

- (id)readPreferenceValue:(PSSpecifier *)specifier {
    NSString *key = [specifier propertyForKey:@"key"];
    if (![key isKindOfClass:NSString.class] || !LXTDefaults()[key]) return nil;
    return LXTReadPreferences()[key];
}

- (void)setPreferenceValue:(id)value specifier:(PSSpecifier *)specifier {
    NSString *key = [specifier propertyForKey:@"key"];
    if (![key isKindOfClass:NSString.class]) return;
    NSNumber *validated = LXTValidatedValue(key, value);
    if (!validated) return;
    CFPreferencesSetAppValue((__bridge CFStringRef)key, (__bridge CFPropertyListRef)validated,
                             (__bridge CFStringRef)LXTPrefsDomain);
    CFPreferencesAppSynchronize((__bridge CFStringRef)LXTPrefsDomain);
    notify_post(LXTNotifyNameUTF8);
}

- (void)resetDefaults {
    NSDictionary *defaults = LXTDefaults();
    for (NSString *key in defaults) {
        CFPreferencesSetAppValue((__bridge CFStringRef)key, (__bridge CFPropertyListRef)defaults[key],
                                 (__bridge CFStringRef)LXTPrefsDomain);
    }
    [self applyNow];
}

- (void)applyNow {
    CFPreferencesAppSynchronize((__bridge CFStringRef)LXTPrefsDomain);
    notify_post(LXTNotifyNameUTF8);
    [self reloadSpecifiers];
}

@end
