"""Build an isolated filming APK from the working client sources."""
import argparse
from pathlib import Path
import os
import shutil
import subprocess

root = Path(__file__).resolve().parents[1]
client = (root / 'work' / 'client').resolve()
parser = argparse.ArgumentParser(description=__doc__)
parser.add_argument('--client', type=Path, default=root.parent / 'client',
                    help='Path to the client directory in a Thingory checkout')
parser.add_argument('--offline', action='store_true', help='Use cached Gradle dependencies')
args = parser.parse_args()
source = args.client.expanduser().resolve()
if not (source / 'androidApp/build.gradle.kts').is_file() or not (source / 'gradlew').is_file():
    parser.error('Pass --client /path/to/thingory/client to select the Thingory Android sources.')
if source.is_relative_to(client) or client.is_relative_to(source):
    parser.error('The source and work/client must be separate directories.')
client.mkdir(parents=True, exist_ok=True)
subprocess.run([
    'rsync', '-a', '--delete', '--exclude=build', '--exclude=.gradle', '--exclude=.kotlin',
    '--exclude=*.log', '--exclude=local.properties', '--exclude=.idea', '--exclude=*.jks',
    '--exclude=*.keystore', '--exclude=iosApp', '--exclude=.git', '--exclude=.env*',
    f'{source}/', str(client),
], check=True)


def replace(path, before, after):
    content = path.read_text()
    if content.count(before) != 1:
        raise ValueError(f'Expected exactly one {before} in {path}')
    path.write_text(content.replace(before, after))


app = client / 'androidApp'
gradle = app / 'build.gradle.kts'
replace(gradle, 'applicationId = "com.thingory.app"', 'applicationId = "com.thingory.app.film"')
replace(gradle, 'dependencies {', '''dependencies {
    implementation(project(":shared"))
    implementation(libs.kotlinx.coroutines.core)''')
manifest = app / 'src/main/AndroidManifest.xml'
replace(manifest, 'android:label="物志"', 'android:label="物志 · 拍摄"')
replace(manifest, 'android:allowBackup="true"', 'android:allowBackup="false"')
activity = app / 'src/main/kotlin/com/thingory/app/android/MainActivity.kt'
replace(activity, '        onAppCreate()', '''        prepareShoot()
        onAppCreate()''')
shutil.copyfile(root / 'capture/PrepareShoot.kt', activity.with_name('PrepareShoot.kt'))
env = dict(os.environ)
env.setdefault('ANDROID_HOME', str(Path.home() / 'Library/Android/sdk'))
gradle_args = ['./gradlew', '--max-workers=5', ':androidApp:assembleDebug']
if args.offline:
    gradle_args.append('--offline')
subprocess.run(gradle_args, cwd=client, env=env, check=True)
shutil.copyfile(app / 'build/outputs/apk/debug/androidApp-debug.apk', root / 'work/film.apk')
