# Fairy 3D

โมเดล 3D ของตัวละครในภาพ `reference/reference.webp` (ภาพหมุนรอบตัว 6 มุม) กับ `reference/sheet2.jpg` (ภาพที่สอง มีหลายมุมกว่า ใช้ดูด้านข้าง ด้านหลัง และมือ) ปั้นด้วยสคริปต์ใน Blender ทั้งตัว ใส่กระดูกแล้ว โฟลเดอร์นี้แยกจากโปรแกรม Fairy และโปรแกรมไม่ได้เรียกใช้

## ไฟล์ที่เอาไปใช้

| ไฟล์ | ใช้กับ |
| --- | --- |
| `export/fairy.blend` | Blender 4.5 ขึ้นไป |
| `export/fairy.glb` | Unity (ผ่าน glTFast), Godot, เว็บ, three.js สีเป็นแบบไม่รับแสง ตรงกับภาพ |
| `export/fairy.fbx` | Unity, Unreal, Maya, Mixamo วัสดุเป็นแบบธรรมดา ให้เปลี่ยนเป็น Unlit หรือ Toon ถ้าอยากได้สีตรงกับภาพ |

กระดูกหลักใช้ชื่อแบบ Humanoid ของ Unity ผมกับกระโปรงมีกระดูกของตัวเอง (`Hair_…`, `Skirt_…`) ใน `fairy.blend` กระโปรงขยับตามขาให้เอง ส่วนใน `.glb` และ `.fbx` ต้องหมุนกระดูกกระโปรงเองหรือใส่ระบบผ้าของโปรแกรมนั้น

ทั้งสามไฟล์เปิดตรวจใน Blender แล้ว ยังไม่ได้ลองเปิดในโปรแกรมอื่น

รูปตรวจงานอยู่ในโฟลเดอร์เดียวกัน: `face.png` (หน้า 6 มุม), `face_compare.png` กับ `compare.png` (เทียบกับภาพต้นฉบับ), `poses.png` (ท่าทดสอบ), `bones.png` (กระดูก)

## ดูและขยับกระดูกใน Blender

1. เปิด `export/fairy.blend` จะเห็นทั้งตัวพร้อมสี กดปุ่มกลางของเมาส์ค้างแล้วลากเพื่อหมุนดูรอบตัว
2. กดปุ่ม Show Overlays (วงกลมสองวงซ้อนกัน มุมขวาบนของช่อง 3D)
3. เปลี่ยน Object Mode ที่มุมซ้ายบนเป็น Pose Mode กระดูกจะขึ้นมา: เหลืองคือตัว เขียวคือนิ้ว แดงคือกระโปรง น้ำเงินคือผม
4. คลิกกระดูกแล้วกด R เพื่อหมุน กด Alt+R เพื่อคืนท่าเดิม

## สร้างใหม่จากสคริปต์

ต้องมี Blender 4.5 แบบ portable ใน `blender/`, ภาพต้นฉบับทั้งสองภาพใน `reference/` และ Python ของโปรเจกต์ (`.venv` ในโฟลเดอร์แม่ มี numpy, OpenCV, Pillow) สองอย่างแรกกับ `work/`, `textures/`, `export/` ไม่ได้อยู่ใน git สั่งจากโฟลเดอร์นี้ตามลำดับ:

```powershell
.\blender\blender.exe --background --factory-startup --python scripts\bake.py
```

```powershell
..\.venv\Scripts\python.exe scripts\paint.py
```

```powershell
.\blender\blender.exe --background work\model.blend --python scripts\rig.py
```

```powershell
.\blender\blender.exe --background work\rigged.blend --python scripts\export.py
```

`FAIRY3D_DRAFT=2` ลดขนาดเทกซ์เจอร์ลงครึ่งหนึ่งเพื่อดูงานเร็ว ต้องใช้ค่าเดียวกันทั้ง `bake.py` และ `paint.py`

| สคริปต์ | หน้าที่ |
| --- | --- |
| `build.py` กับ `head.py`, `ear.py`, `hair.py`, `coat.py`, `neck.py`, `hands.py`, `legs.py` | รูปทรง หน่วยเป็นพิกเซลของภาพอ้างอิง |
| `bake.py` → `paint.py` | คลี่ผิว แล้ววาดเทกซ์เจอร์ |
| `look.py`, `compare.py` | ถ่ายภาพโมเดล และวัดเส้นรอบตัวเทียบกับภาพ ตรวจหน้าให้ใช้ `look.py --near 0.5` (กล้องมีระยะใกล้ไกล) เพราะภาพแบนมองไม่เห็นว่าตาหันออกข้าง |
| `rig.py`, `pose.py` | กระดูกกับน้ำหนัก และท่าทดสอบ |
| `export.py`, `check.py` | ส่งออก แล้วเปิดไฟล์ที่ส่งออกมาตรวจ |
