#define LXT_TESTING 1
#import "../Tweak.m"

static NSMutableArray *LXTChecks;
static NSUInteger LXTHookCalls, LXTLayoutCalls;
__attribute__((visibility("default"))) void MSHookMessageEx(Class cls, SEL sel, IMP replacement, IMP *original) {
    Method method = class_getInstanceMethod(cls, sel);
    *original = class_getMethodImplementation(cls, sel);
    const char *types = method_getTypeEncoding(method);
    if (!class_addMethod(cls, sel, replacement, types)) class_replaceMethod(cls, sel, replacement, types);
    LXTHookCalls++;
}
@interface CSProminentTimeView : UIView
@end
@implementation CSProminentTimeView
- (void)layoutSubviews { [super layoutSubviews]; LXTLayoutCalls++; }
@end

static void Check(BOOL result, NSString *name) {
    [LXTChecks addObject:@{@"name":name,@"pass":@(result)}];
    NSLog(@"%@ %@", result ? @"PASS" : @"FAIL", name);
}
static BOOL Near(CGFloat a, CGFloat b) { return fabs(a-b) < 0.001; }

static void RunTests(UIWindow *window) {
    LXTChecks = [NSMutableArray array];
    Check([LXTValidatedValue(@"StretchY", @(NAN)) isEqual:@1.0], @"NaN uses safe default");
    Check([LXTValidatedValue(@"StretchX", @(INFINITY)) isEqual:@1.0], @"Infinity uses safe default");
    Check([LXTValidatedValue(@"StretchX", @99) isEqual:@3.0], @"Upper clamp");
    Check([LXTValidatedValue(@"StretchY", @-2) isEqual:@0.5], @"Lower clamp");
    Check([LXTValidatedValue(@"StretchY", @"bad") isEqual:@1.0], @"Invalid string rejected");
    Check([LXTValidatedValue(@"Enabled", NSNull.null) isEqual:@YES], @"Invalid toggle rejected");
    Check(LXTValidatedValue(@"other", @1) == nil, @"Unknown key rejected");
    Check(LXTValidMethod(CSProminentTimeView.class, @selector(layoutSubviews)), @"Void no-arg ABI accepted");
    Check(!LXTValidMethod(CSProminentTimeView.class, @selector(description)), @"Wrong return ABI rejected");
    Check(!LXTValidMethod(CSProminentTimeView.class, @selector(setFrame:)), @"Wrong argument count rejected");
    IMP parentLayout = class_getMethodImplementation(UIView.class, @selector(layoutSubviews));
    IMP parentWindow = class_getMethodImplementation(UIView.class, @selector(didMoveToWindow));
    LXTInstall(); LXTInstall();
    Check(LXTHookCalls == 2 && LXTHooksInstalled, @"Install once per method");
    Check(parentLayout == class_getMethodImplementation(UIView.class,@selector(layoutSubviews)) &&
          parentWindow == class_getMethodImplementation(UIView.class,@selector(didMoveToWindow)), @"Superclass methods unchanged");
    CSProminentTimeView *view = [[CSProminentTimeView alloc] initWithFrame:CGRectMake(20,100,200,100)];
    [window.rootViewController.view addSubview:view];
    LXTEnabled = YES; LXTScaleX = 1.2; LXTScaleY = 2.0;
    CGFloat originalTop = CGRectGetMinY(view.frame);
    LXTRefresh(view);
    Check(Near(view.layer.transform.m11,1.2) && Near(view.layer.transform.m22,2.0), @"X and Y scales applied");
    Check(Near(CGRectGetMinY(view.frame),originalTop), @"Top edge stays fixed");
    CATransform3D applied = view.layer.transform;
    for (int i=0;i<50;i++) LXTRefresh(view);
    Check(CATransform3DEqualToTransform(applied,view.layer.transform), @"Repeated refresh does not accumulate");
    NSUInteger before = LXTLayoutCalls;
    [view setNeedsLayout]; [view layoutIfNeeded];
    Check(LXTLayoutCalls > before, @"Original layout is forwarded");
    Check(CATransform3DEqualToTransform(applied,view.layer.transform), @"Layout reapply is idempotent");
    LXTEnabled = NO; LXTRefresh(view);
    Check(CATransform3DIsIdentity(view.layer.transform), @"Disable restores native identity");
    CATransform3D native = CATransform3DMakeTranslation(7,13,0);
    native = CATransform3DRotate(native,0.1,0,0,1);
    view.layer.transform=native;
    LXTEnabled=YES; LXTRefresh(view); LXTEnabled=NO; LXTRefresh(view);
    Check(CATransform3DEqualToTransform(native,view.layer.transform), @"Existing native rotation and translation restored");
    LXTEnabled=YES; LXTRefresh(view);
    CATransform3D newer = CATransform3DMakeTranslation(40,80,0);
    view.layer.transform=newer; LXTEnabled=NO; LXTRefresh(view);
    Check(CATransform3DEqualToTransform(newer,view.layer.transform), @"Newer system transform wins");
    view.layer.transform=CATransform3DIdentity;
    LXTEnabled=YES; LXTScaleX=1; LXTScaleY=1; LXTRefresh(view);
    Check(!LXTState(view).ownsTransform, @"Defaults do not own or alter native transform");
    LXTScaleY=2; LXTRefresh(view); [view removeFromSuperview];
    Check(CATransform3DIsIdentity(view.layer.transform), @"Detach removes our transform");
    [window.rootViewController.view addSubview:view];
    Check(Near(view.layer.transform.m22,2), @"Reattach applies configured scale");
    CFPreferencesSetAppValue(CFSTR("StretchY"), (__bridge CFPropertyListRef)@1.5, (__bridge CFStringRef)LXTPrefsDomain);
    CFPreferencesAppSynchronize((__bridge CFStringRef)LXTPrefsDomain);
    dispatch_async(dispatch_get_global_queue(QOS_CLASS_DEFAULT,0), ^{ LXTPrefsChanged(NULL,NULL,NULL,NULL,NULL); });
    NSDate *deadline=[NSDate dateWithTimeIntervalSinceNow:0.4];
    while ([deadline timeIntervalSinceNow]>0) [NSRunLoop.currentRunLoop runUntilDate:[NSDate dateWithTimeIntervalSinceNow:0.02]];
    Check(Near(LXTScaleY,1.5) && Near(view.layer.transform.m22,1.5), @"Worker notification reloads visible view on main queue");
    for (NSString *key in LXTDefaults()) CFPreferencesSetAppValue((__bridge CFStringRef)key,NULL,(__bridge CFStringRef)LXTPrefsDomain);
    CFPreferencesAppSynchronize((__bridge CFStringRef)LXTPrefsDomain);
    LXTReload();
    Check(Near(LXTScaleY,1.0) && CATransform3DIsIdentity(view.layer.transform), @"Removing keys restores defaults, not stale cache");
    BOOL pass=YES;
    for (NSDictionary *check in LXTChecks) if (![check[@"pass"] boolValue]) pass=NO;
    NSDictionary *result=@{@"pass":@(pass),@"checks":LXTChecks,@"count":@(LXTChecks.count)};
    NSString *out=[NSHomeDirectory() stringByAppendingPathComponent:@"Documents/tests-result.json"];
    [NSFileManager.defaultManager createDirectoryAtPath:out.stringByDeletingLastPathComponent withIntermediateDirectories:YES attributes:nil error:NULL];
    NSData *json=[NSJSONSerialization dataWithJSONObject:result options:NSJSONWritingPrettyPrinted error:NULL];
    [json writeToFile:out atomically:YES];
    NSLog(@"LXT_TEST_RESULT %@",pass ? @"PASS" : @"FAIL");
}
@interface LXTTestDelegate : UIResponder <UIApplicationDelegate>
@property(nonatomic,strong) UIWindow *window;
@end
@implementation LXTTestDelegate
- (BOOL)application:(UIApplication *)app didFinishLaunchingWithOptions:(NSDictionary *)options {
    (void)app; (void)options;
    // Geometry tests need a deterministic viewport, not the deprecated global screen.
    self.window=[[UIWindow alloc] initWithFrame:CGRectMake(0,0,390,844)];
    self.window.rootViewController=[UIViewController new];
    [self.window makeKeyAndVisible];
    dispatch_async(dispatch_get_main_queue(), ^{ RunTests(self.window); });
    return YES;
}
@end
int main(int argc, char **argv) { @autoreleasepool { return UIApplicationMain(argc,argv,nil,NSStringFromClass(LXTTestDelegate.class)); } }
