#import <AppKit/AppKit.h>
#import <node_api.h>
#import <UniformTypeIdentifiers/UniformTypeIdentifiers.h>

// Creating the symbols in AppKit respects the installed macOS symbol set.
// Only template alpha is sent to Chromium. No Apple font or symbol is bundled.
static napi_value text(napi_env env, NSString *s) {
    napi_value v;
    napi_create_string_utf8(env, s.UTF8String ?: "", NAPI_AUTO_LENGTH, &v);
    return v;
}

static napi_value symbol(napi_env env, napi_callback_info info) {
    @autoreleasepool {
        napi_value args[1];
        size_t n=1;
        napi_get_cb_info(env,info,&n,args,NULL,NULL);
        char name[120]={0};
        if (!n || napi_get_value_string_utf8(env,args[0],name,sizeof(name),NULL)!=napi_ok)
            return text(env,@"");
        NSImage *base=[NSImage imageWithSystemSymbolName:@(name) accessibilityDescription:nil];
        if (!base) return text(env,@"");
        NSImageSymbolConfiguration *cfg=[NSImageSymbolConfiguration configurationWithPointSize:48 weight:NSFontWeightRegular scale:NSImageSymbolScaleMedium];
        NSImage *im=[base imageWithSymbolConfiguration:cfg] ?: base;
        NSBitmapImageRep *rep=[[NSBitmapImageRep alloc] initWithBitmapDataPlanes:NULL pixelsWide:80 pixelsHigh:80 bitsPerSample:8 samplesPerPixel:4 hasAlpha:YES isPlanar:NO colorSpaceName:NSDeviceRGBColorSpace bytesPerRow:0 bitsPerPixel:0];
        [NSGraphicsContext saveGraphicsState];
        NSGraphicsContext.currentContext=[NSGraphicsContext graphicsContextWithBitmapImageRep:rep];
        CGFloat s=87.0/MAX(im.size.width,im.size.height);
        CGFloat w=im.size.width*s,h=im.size.height*s;
        [im drawInRect:NSMakeRect((80-w)/2,(80-h)/2,w,h) fromRect:NSZeroRect operation:NSCompositingOperationSourceOver fraction:1];
        [NSGraphicsContext restoreGraphicsState];
        NSData *data=[rep representationUsingType:NSBitmapImageFileTypePNG properties:@{}];
        return text(env,[data base64EncodedStringWithOptions:0]);
    }
}

static NSView *windowView(napi_env env,napi_value buffer) {
    void *bytes=NULL; size_t length=0;
    if (napi_get_buffer_info(env,buffer,&bytes,&length)!=napi_ok || length!=sizeof(void *)) return nil;
    return (__bridge NSView *)(*(void **)bytes);
}

static __weak NSView *material;
static napi_value sidebar(napi_env env,napi_callback_info info) {
    napi_value args[2],result;
    size_t n=2;
    napi_get_cb_info(env,info,&n,args,NULL,NULL);
    napi_get_undefined(env,&result);
    if (n<2) return result;
    NSView *view=windowView(env,args[0]);
    NSWindow *window=view.window;
    if (!window) return result;
    int32_t width=0; napi_get_value_int32(env,args[1],&width);
    NSView *host=window.contentView;

    if (@available(macOS 26.0,*)) {
        if (material.superview!=host && width>0) {
            NSGlassEffectView *pane=[[NSGlassEffectView alloc] initWithFrame:NSZeroRect];
            pane.cornerRadius=19;
            pane.autoresizingMask=NSViewHeightSizable|NSViewMaxXMargin;
            NSView *backdrop=nil;
            for (NSView *v in host.subviews) if ([v isKindOfClass:[NSVisualEffectView class]]) {backdrop=v;break;}
            pane.contentView=[[NSView alloc] initWithFrame:pane.bounds];
            [host addSubview:pane positioned:backdrop?NSWindowAbove:NSWindowBelow relativeTo:backdrop];
            material=pane;
        }
        material.hidden=width<=0;
        if(width>0) material.frame=NSMakeRect(8,8,MAX(1,width-10),MAX(1,NSHeight(host.bounds)-16));

    }
    napi_create_int32(env,(int32_t)window.windowNumber,&result);
    return result;
}
static napi_value prefs(napi_env env,napi_callback_info info) {
    NSWorkspace *w=NSWorkspace.sharedWorkspace;
    NSColor *color=[NSColor.controlAccentColor colorUsingColorSpace:NSColorSpace.sRGBColorSpace];
    NSString *hex=[NSString stringWithFormat:@"#%02x%02x%02x",(int)round(255*color.redComponent),(int)round(255*color.greenComponent),(int)round(255*color.blueComponent)];
    NSDictionary *prefs=@{@"accent":hex,@"opaque":@(w.accessibilityDisplayShouldReduceTransparency),
        @"contrast":@(w.accessibilityDisplayShouldIncreaseContrast),@"motion":@(w.accessibilityDisplayShouldReduceMotion)};
    return text(env,[[NSString alloc] initWithData:[NSJSONSerialization dataWithJSONObject:prefs options:0 error:nil] encoding:NSUTF8StringEncoding]);
}

// Limit device classification to this app's own scroll events. The renderer
// asks once per wheel gesture and falls back if no recent native event exists.
static int lastPrecise=-1;
static NSTimeInterval lastWheel=0;
static id wheelMonitor=nil;
static napi_value precision(napi_env env,napi_callback_info info) {
    napi_value v;
    NSTimeInterval now=NSProcessInfo.processInfo.systemUptime;
    napi_create_int32(env,(now-lastWheel<0.25)?lastPrecise:-1,&v);
    return v;
}
// Launch Services is the source of truth for the Settings panel. Never
// install a handler for a broad type like public.data or a generic scheme.
static NSString *pendingIdentifier=nil;
static NSString *lastFailedIdentifier=nil;
static NSString *lastFailure=nil;
static napi_value handler(napi_env env,napi_callback_info info) {
    @autoreleasepool {
        napi_value args[2];size_t count=2;
        napi_get_cb_info(env,info,&count,args,NULL,NULL);
        char ext[32]={0};bool change=false;
        if(!count||napi_get_value_string_utf8(env,args[0],ext,sizeof(ext),NULL)!=napi_ok)return text(env,@"unsupported");
        if(count>1)napi_get_value_bool(env,args[1],&change);
        NSString *suffix=@(ext);
        UTType *type=[UTType typeWithFilenameExtension:suffix];
        if(!type||![type.tags[UTTagClassFilenameExtension] containsObject:suffix])return text(env,@"unsupported");
        NSWorkspace *ws=NSWorkspace.sharedWorkspace;
        NSURL *target=NSBundle.mainBundle.bundleURL;
        NSString *key=type.identifier;
        if([key isEqualToString:pendingIdentifier])return text(env,@"pending");
        NSURL *owner=[ws URLForApplicationToOpenContentType:type];
        if([owner.URLByResolvingSymlinksInPath.path isEqualToString:target.URLByResolvingSymlinksInPath.path])return text(env,@"owned");
        if(!change){
            if([lastFailedIdentifier isEqualToString:key])return text(env,[@"error " stringByAppendingString:lastFailure ?: @"未更改"]);
            return text(env,@"other");
        }
        if(pendingIdentifier||![NSBundle.mainBundle.bundleIdentifier isEqualToString:@"local.powertest.drawings"])return text(env,@"unavailable");
        NSMutableSet *permitted=[NSMutableSet set];
        for(NSDictionary *group in [NSBundle.mainBundle objectForInfoDictionaryKey:@"CFBundleDocumentTypes"]){
            if([group[@"LSHandlerRank"] isEqualToString:@"Owner"]&&group[@"CFBundleTypeExtensions"])
                [permitted addObjectsFromArray:group[@"CFBundleTypeExtensions"]];
        }
        for(NSString *alias in type.tags[UTTagClassFilenameExtension]){
            if(![permitted containsObject:alias.lowercaseString])return text(env,@"unsupported");
        }
        if(![permitted containsObject:suffix])return text(env,@"unsupported");
        pendingIdentifier=key;lastFailedIdentifier=nil;lastFailure=nil;
        [ws setDefaultApplicationAtURL:target toOpenContentType:type completionHandler:^(NSError *error){
            dispatch_async(dispatch_get_main_queue(),^{
                if(error){lastFailedIdentifier=key;lastFailure=error.localizedDescription;}
                pendingIdentifier=nil;
            });
        }];
        return text(env,@"pending");
    }
}


static void dispose(void *unused) {
    if(wheelMonitor){[NSEvent removeMonitor:wheelMonitor];wheelMonitor=nil;}
}
static napi_value init(napi_env env,napi_value exports) {
    wheelMonitor=[NSEvent addLocalMonitorForEventsMatchingMask:NSEventMaskScrollWheel handler:^NSEvent *(NSEvent *e) {
        lastPrecise=e.hasPreciseScrollingDeltas ? 1:0;
        lastWheel=NSProcessInfo.processInfo.systemUptime;
        return e;
    }];
    napi_add_env_cleanup_hook(env,dispose,NULL);

    napi_property_descriptor props[]={{"symbol",NULL,symbol,NULL,NULL,NULL,napi_default,NULL},
      {"sidebar",NULL,sidebar,NULL,NULL,NULL,napi_default,NULL},{"precision",NULL,precision,NULL,NULL,NULL,napi_default,NULL},
      {"handler",NULL,handler,NULL,NULL,NULL,napi_default,NULL},
      {"prefs",NULL,prefs,NULL,NULL,NULL,napi_default,NULL}};
    napi_define_properties(env,exports,sizeof(props)/sizeof(props[0]),props);
    return exports;
}
NAPI_MODULE(drawingsMac,init)
