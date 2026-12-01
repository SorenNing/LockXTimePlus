#import "LXTRootListController.h"
#import <Preferences/PSSpecifier.h>
#import <notify.h>
#import "../LXTPreferences.h"

@interface LXTRootListController ()
@property(nonatomic, strong) NSMutableArray *lxtSpecifiers;
@end

@implementation LXTRootListController

- (NSMutableArray *)specifiers {
    if (!self.lxtSpecifiers) self.lxtSpecifiers = [self loadSpecifiersFromPlistName:@"Root" target:self];
    return self.lxtSpecifiers;
}

- (void)reloadSpecifiers {
    self.lxtSpecifiers = nil;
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
