#!/usr/bin/env bash
# ============================================================
# Mini IDM على لينكس — تثبيت بضغطة واحدة (Linux Mint / Ubuntu)
#
# الاستخدام:
#   1) حط الملف ده جوه مجلد المشروع (جنب downloader.py و build.sh)
#   2) افتح Terminal جوه المجلد واكتب:  bash install-linux.sh
#
# اللي بيعمله:
#   1) يثبّت الاحتياجات: python3 + pip + tkinter + ffmpeg
#   2) يبني البرنامج (bash build.sh) ويطلع dist/MiniIDM
#   3) يعمل أيقونة Mini IDM في قائمة البرامج (زي Start Menu في ويندوز)
#      عشان تفتحه بعد كده من القائمة من غير Terminal
#
# ملحوظة: مجلد المشروع لازم يفضل في مكانه الثابت بعد التثبيت،
# لأن أيقونة القائمة والإضافة بيشاوروا عليه.
# ============================================================
set -e
cd "$(dirname "$0")"
PROJECT_DIR="$(pwd)"

if [ ! -f downloader.py ] || [ ! -f build.sh ]; then
  echo "❌ الملف ده لازم يكون جوه مجلد مشروع Mini IDM (جنب downloader.py)."
  echo "   انقله هناك وجرّب تاني."
  exit 1
fi

if [ "$1" != "--skip-build" ]; then
  echo "============================================"
  echo " خطوة 1: تثبيت الاحتياجات (هيطلب كلمة السر)..."
  echo "============================================"
  sudo apt update
  sudo apt install -y python3 python3-pip python3-tk ffmpeg

  echo ""
  echo "============================================"
  echo " خطوة 2: بناء البرنامج (بياخد كام دقيقة)..."
  echo "============================================"
  bash build.sh
fi

if [ ! -f dist/MiniIDM ]; then
  echo "❌ ملف dist/MiniIDM مش موجود — البناء ما كمّلش."
  echo "   صوّر رسالة الخطأ اللي ظهرت وابعتها لي."
  exit 1
fi
chmod +x dist/MiniIDM

echo ""
echo "============================================"
echo " خطوة 3: أيقونة Mini IDM في قائمة البرامج..."
echo "============================================"
APPS_DIR="$HOME/.local/share/applications"
mkdir -p "$APPS_DIR"
cat > "$APPS_DIR/mini-idm.desktop" <<EOF
[Desktop Entry]
Type=Application
Name=Mini IDM
Comment=مدير تحميل — فيديو وملفات مباشرة
Exec="$PROJECT_DIR/dist/MiniIDM"
Path=$PROJECT_DIR
Icon=emblem-downloads
Terminal=false
Categories=Network;FileTransfer;
EOF
chmod +x "$APPS_DIR/mini-idm.desktop"
command -v update-desktop-database >/dev/null 2>&1 && \
  update-desktop-database "$APPS_DIR" >/dev/null 2>&1 || true

echo ""
echo "✅ خلص! دلوقتي:"
echo "   1) افتح Mini IDM من قائمة البرامج (دوّر على Mini IDM)."
echo "   2) الإضافة: افتح chrome://extensions أو brave://extensions،"
echo "      فعّل Developer mode، دوس Load unpacked، واختار مجلد:"
echo "      $PROJECT_DIR/extension"
echo "   3) سيب البرنامج شغال واستخدم الإضافة في المتصفح زي ويندوز."
