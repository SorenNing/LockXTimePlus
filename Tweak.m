#import <UIKit/UIKit.h>
#import <QuartzCore/QuartzCore.h>
#import <objc/runtime.h>
#import <dlfcn.h>
#import <string.h>
#import "LXTPreferences.h"

@interface LXTViewState : NSObject
@property(nonatomic) BOOL applying;
@property(nonatomic) BOOL ownsTransform;
@property(nonatomic) CATransform3D baseTransform;
@property(nonatomic) CATransform3D appliedTransform;
@end
@implementation LXTViewState
@end

static char LXTStateKey;
static NSHashTable<UIView *> *LXTViews;
static BOOL LXTEnabled = YES;
static CGFloat LXTScaleX = 1.0, LXTScaleY = 1.0;
static BOOL LXTPrefsPending;
static BOOL LXTHooksInstalled;
static void (*LXTOriginalLayout)(id, SEL);
static void (*LXTOriginalWindow)(id, SEL);

static LXTViewState *LXTState(UIView *view) {
    LXTViewState *state = objc_getAssociatedObject(view, &LXTStateKey);
    if (!state) {
        state = [LXTViewState new];
        objc_setAssociatedObject(view, &LXTStateKey, state, OBJC_ASSOCIATION_RETAIN_NONATOMIC);
    }
    if (!LXTViews) LXTViews = [NSHashTable weakObjectsHashTable];
    [LXTViews addObject:view];
    return state;
}

static void LXTSetTransform(UIView *view, CATransform3D transform) {
    if (CATransform3DEqualToTransform(view.layer.transform, transform)) return;
    [CATransaction begin];
    [CATransaction setDisableActions:YES];
    view.layer.transform = transform;
    [CATransaction commit];
}

// Remove only our last delta; a newer transform written by the system wins.
static void LXTRestore(UIView *view, LXTViewState *state) {
    if (state.ownsTransform && CATransform3DEqualToTransform(view.layer.transform, state.appliedTransform)) {
        LXTSetTransform(view, state.baseTransform);
    }
    state.ownsTransform = NO;
}

static void LXTApply(UIView *view, LXTViewState *state) {
    if (!LXTEnabled || !view.window || (LXTScaleX == 1.0 && LXTScaleY == 1.0)) return;
    CGFloat height = CGRectGetHeight(view.bounds);
    CGFloat anchor = view.layer.anchorPoint.y;
    if (!isfinite(height) || height <= 0 || !isfinite(anchor)) return;
    CATransform3D delta = CATransform3DMakeScale(LXTScaleX, LXTScaleY, 1.0);
    // Translation is in unscaled local coordinates: preserve the top edge.
    delta.m42 = height * anchor * (LXTScaleY - 1.0);
    state.baseTransform = view.layer.transform;
    state.appliedTransform = CATransform3DConcat(delta, state.baseTransform);
    state.ownsTransform = YES;
    LXTSetTransform(view, state.appliedTransform);
}

static void LXTRefresh(UIView *view) {
    if (![NSThread isMainThread]) return;
    LXTViewState *state = LXTState(view);
    if (state.applying) return;
    state.applying = YES;
    @try {
        LXTRestore(view, state);
        LXTApply(view, state);
    } @finally {
        state.applying = NO;
    }
}

static void LXTLayout(id object, SEL selector) {
    if (![NSThread isMainThread]) {
        if (LXTOriginalLayout) LXTOriginalLayout(object, selector);
        return;
    }
    UIView *view = object;
    LXTViewState *state = LXTState(view);
    if (state.applying) {
        if (LXTOriginalLayout) LXTOriginalLayout(object, selector);
        return;
    }
    state.applying = YES;
    @try {
        // UIKit receives its native geometry, not last frame's stretched frame.
        LXTRestore(view, state);
        if (LXTOriginalLayout) LXTOriginalLayout(object, selector);
        LXTApply(view, state);
    } @finally {
        state.applying = NO;
    }
}

static void LXTWindow(id object, SEL selector) {
    if (LXTOriginalWindow) LXTOriginalWindow(object, selector);
    LXTRefresh(object);
}

static void LXTReload(void) {
    NSDictionary *prefs = LXTReadPreferences();
    LXTEnabled = [prefs[@"Enabled"] boolValue];
    LXTScaleX = [prefs[@"StretchX"] doubleValue];
    LXTScaleY = [prefs[@"StretchY"] doubleValue];
    for (UIView *view in LXTViews.allObjects) LXTRefresh(view);
}

static void LXTPrefsChanged(CFNotificationCenterRef center, void *observer,
                            CFStringRef name, const void *object, CFDictionaryRef info) {
    (void)center; (void)observer; (void)name; (void)object; (void)info;
    dispatch_async(dispatch_get_main_queue(), ^{
        if (LXTPrefsPending) return;
        LXTPrefsPending = YES;
        dispatch_after(dispatch_time(DISPATCH_TIME_NOW, 50 * NSEC_PER_MSEC), dispatch_get_main_queue(), ^{
            LXTPrefsPending = NO;
            LXTReload();
        });
    });
}

static BOOL LXTValidMethod(Class cls, SEL selector) {
    Method method = class_getInstanceMethod(cls, selector);
    if (!method || method_getNumberOfArguments(method) != 2) return NO;
    char *type = method_copyReturnType(method);
    BOOL valid = type && strcmp(type, @encode(void)) == 0;
    free(type);
    return valid;
}

static void LXTInstall(void) {
    if (LXTHooksInstalled) return;
    Class cls = NSClassFromString(@"CSProminentTimeView");
    typedef void (*LXTHookFunction)(Class, SEL, IMP, IMP *);
    LXTHookFunction hook = (LXTHookFunction)dlsym(RTLD_DEFAULT, "MSHookMessageEx");
    if (!cls || ![cls isSubclassOfClass:UIView.class] || !hook ||
        !LXTValidMethod(cls, @selector(layoutSubviews)) ||
        !LXTValidMethod(cls, @selector(didMoveToWindow))) return;
    LXTHooksInstalled = YES;
    hook(cls, @selector(layoutSubviews), (IMP)LXTLayout, (IMP *)&LXTOriginalLayout);
    hook(cls, @selector(didMoveToWindow), (IMP)LXTWindow, (IMP *)&LXTOriginalWindow);
}

#ifndef LXT_TESTING
__attribute__((constructor)) static void LXTInitialize(void) {
    @autoreleasepool {
        // No private relaunch selectors, shell commands or automatic respring.
        dispatch_async(dispatch_get_main_queue(), ^{
            LXTReload();
            LXTInstall();
            [NSNotificationCenter.defaultCenter addObserverForName:UIApplicationDidFinishLaunchingNotification
                object:nil queue:NSOperationQueue.mainQueue usingBlock:^(__unused NSNotification *note) {
                    LXTInstall();
                }];
            CFNotificationCenterAddObserver(CFNotificationCenterGetDarwinNotifyCenter(), NULL,
                LXTPrefsChanged, (__bridge CFStringRef)@(LXTNotifyName), NULL,
                CFNotificationSuspensionBehaviorCoalesce);
        });
    }
}
#endif
