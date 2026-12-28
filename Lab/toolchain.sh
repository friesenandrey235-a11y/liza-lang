#!/bin/bash
# Linux x86_64. Проверяем содержимое перед распаковкой.
set -eu
cd "$(dirname "$0")/.."
sdk="${LAB_SDK:-$PWD/build/41/sdk}"
mkdir -p "$sdk"
cd "$sdk"
fetch(){
    if [ ! -e "$2" ]; then curl --fail --silent --show-error --location --retry 2 "$1" -o "$2"; fi
    echo "$3  $2" | sha256sum --check
}
fetch https://corretto.aws/downloads/resources/17.0.21.1.2/amazon-corretto-17.0.21.1.2-linux-x64.tar.gz jdk.tar.gz d8a350b5988f58e6186ddc1db584af170e9d56862816d4a578e9570d85307e2c
fetch https://repo.maven.apache.org/maven2/org/robolectric/android-all/15-robolectric-12650502/android-all-15-robolectric-12650502.jar android.jar 6c0670454f6fcee9f1b17aa393e81d71bf26e7e6ae7c5777ed3924b062191d5b
base=https://dl.google.com/dl/android/maven2/com/android/tools
fetch $base/build/aapt2/8.9.1-12782657/aapt2-8.9.1-12782657-linux.jar aapt.jar 8cedaf4d9166beac9074d96eda54792158507f9e7aa65b0e4daa0e86aa511ded
fetch $base/r8/8.7.18/r8-8.7.18.jar r8.jar 58366f77067207c39a17d469de7b05701d2877212a9c55201bcb0af43e59e903
fetch $base/build/apksig/8.9.1/apksig-8.9.1.jar apksig.jar c070ed1394629d74641aa0906f60b2ffa1ee77e6366a1f93437f59717b1aeb89
mkdir -p jdk
tar xzf jdk.tar.gz --strip-components=1 -C jdk
unzip -o aapt.jar aapt2
chmod +x aapt2
./aapt2 version
