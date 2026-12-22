# Routers phone app

Kotlin + Compose, Android 11+ (minSdk 30), the platform LocationManager; packages as order-checker's
app (`../../docs/CODE_RULES.md` §2.2). Behaviour: `../../docs/SYSTEM_REFERENCE.md` §4.

```bash
./gradlew lintDebug testDebugUnitTest assembleDebug                 # debug: com.bakingholic.routers.debug, prefills 10.0.2.2:8090
./gradlew assembleDebug -Prt.defaultServer=http://10.0.2.2:<port>   # another local backend; never production
./gradlew assembleRelease -Prt.unsignedRelease=true                 # as CI; a signed release needs keystore.properties or RT_*
```

Version: `gradle.properties` (`rt.versionCode` + 1 for every published APK, never reused).
