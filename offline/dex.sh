#!/usr/bin/env bash
set -euo pipefail
mkdir -p build/java build/dex
java -m jdk.compiler/com.sun.tools.javac.Main -encoding UTF-8 -source 8 -target 8 -bootclasspath "$ANDROID_JAR:$ANDROID_HOME/build-tools/36.0.0/core-lambda-stubs.jar" -d build/java code/org/gusigame/welcome/*.java stub/com/epicgames/unreal/SplashActivity.java
java -m jdk.jartool/sun.tools.jar.Main cf build/launcher-compile-only.jar -C build/java com
java -m jdk.jartool/sun.tools.jar.Main cf build/load.jar -C build/java org
d8 --min-api 29 --lib "$ANDROID_JAR" --classpath build/launcher-compile-only.jar --output build/dex build/load.jar
dexdump -c build/dex/classes.dex
dexdump -d build/dex/classes.dex >build/loader.txt
grep -E 'Class descriptor|name  +: .(show|dispose|resume).' build/loader.txt |head -24
