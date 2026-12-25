import os, json, secrets, shutil, time, re, zipfile, io, urllib.request, urllib.error
from pathlib import Path
from functools import wraps
import ArisuFxPy
# ArisuFxPy documents this switch as the safe fallback when its C typetree
# reader fails on serialized Unity objects (for example Texture2D).
try:
    from ArisuFxPy.helpers import TypeTreeHelper
    TypeTreeHelper.read_typetree_boost = False
except Exception:
    # Keep startup compatible with package builds that do not expose the helper.
    TypeTreeHelper = None
from flask import Flask, request, redirect, url_for, session, flash, render_template, send_file, abort
from werkzeug.utils import secure_filename
from werkzeug.routing import BaseConverter

class SignedIntConverter(BaseConverter):
    regex = r"-?\d+"
    def to_python(self, value): return int(value)
    def to_url(self, value): return str(int(value))

app = Flask(__name__)
app.url_map.converters["signed_int"] = SignedIntConverter
app.secret_key = os.environ.get("SECRET_KEY") or secrets.token_hex(32)
app.config.update(
    MAX_CONTENT_LENGTH=100 * 1024 * 1024,
    SESSION_COOKIE_HTTPONLY=True,
    SESSION_COOKIE_SAMESITE="Lax",
    SESSION_COOKIE_SECURE=os.environ.get("COOKIE_SECURE", "true").lower() == "true",
    PERMANENT_SESSION_LIFETIME=60 * 60 * 8,
)
SITE_PASSWORD = os.environ.get("SITE_PASSWORD", "")
ROOT = Path(os.environ.get("UPLOAD_DIR", "/tmp/chiko_uabe_workspaces"))
ROOT.mkdir(parents=True, exist_ok=True)
MAX_BATCH = 200
PAGE_SIZE = 100

# Fixed Unity Shader PathIDs and color templates hosted in the project GitHub.
SHADER_SCAN_PATH_IDS = (
    -6752853195891321129,
    -3333330928057165289,
    -2201932135457296856,
    839317541599106419,
    6276975003217442154,
)
OPTIONAL_SHADER_SCAN_PATH_IDS = (
    -6752853195891321129,
    -723329848025175956,
    -2201932135457296856,
    -3333330928057165289,
    6276975003217442154,
    839317541599106419,
)
SHADER_COLOR_FILES = {
    "red": "red.txt",
    "yellow": "yellow.txt",
    "blue": "blue.txt",
    "coldblue": "coldblue.txt",
    "green": "green.txt",
    "purple": "purple.txt",
}
SHADER_TEMPLATE_BASE = "https://raw.githubusercontent.com/madmadaldyn459-rgb/UABE/main/shader_colors/"


PACKERS = ('original','lzma','lz4','lz4hc','none')

def _serialize_environment(env, packer='original'):
    if packer not in PACKERS:
        raise ValueError('طريقة الضغط غير معروفة.')

    file_obj = getattr(env, 'file', None)
    save_method = getattr(file_obj, 'save', None)
    if callable(save_method):
        raw = save_method(packer=packer)
        if isinstance(raw, (bytes, bytearray, memoryview)):
            return bytes(raw)

    parsed_files = getattr(env, 'files', None)
    if isinstance(parsed_files, dict):
        saveable = [(name, item) for name, item in parsed_files.items()
                    if callable(getattr(item, 'save', None))]
        if len(saveable) == 1:
            raw = saveable[0][1].save(packer=packer)
            if isinstance(raw, (bytes, bytearray, memoryview)):
                return bytes(raw)
        if len(saveable) > 1:
            raise ValueError(
                'يحتوي الملف على عدة ملفات Unity داخلية ولا يمكن إخراجها كملف واحد بهذه الطريقة. '
                'جرّب ملف AssetBundle الأصلي أو أرسل الملف لفحص بنية الحاوية.'
            )

    raise TypeError(
        'لم يُعثر على كائن Unity قابل للحفظ. تم العثور على قارئ بيانات فقط؛ '
        'تأكد أن الملف رُفع وفتح بصيغة Unity مدعومة.'
    )

def save_env_packed(env, output, packer='original'):
    raw = _serialize_environment(env, packer)
    Path(output).write_bytes(raw)

def _clean_name(s): return re.sub(r'[^A-Za-z0-9._-]+','_',str(s))[:80] or 'object'

def _export_object(obj, fmt, out):
    typ=type_name(obj)
    pid=int(obj.path_id)
    name=obj_name(obj)
    if fmt=='txt' and typ=='TextAsset':
        asset=obj.parse_as_object()
        val=getattr(asset,'m_Script',None)
        if val is None:
            raise ValueError('m_Script غير موجود في TextAsset.')
        content=val.decode('utf-8','replace') if isinstance(val,bytes) else str(val)
    else:
        # TXT for non-TextAsset objects intentionally contains the complete
        # editable typetree as readable, indented JSON syntax. Keeping the body
        # JSON-compatible also allows the existing TXT replacement route to
        # round-trip the values without losing their native types.
        data=obj.parse_as_dict()
        if not isinstance(data,dict):
            raise ValueError(f'تعذّر قراءة Typetree للعنصر {typ} (PathID {pid}).')
        content=json.dumps(data,ensure_ascii=False,indent=4,default=str)
    path=Path(out)/f'CHIKO_{pid}_{_clean_name(name)}.{fmt}'
    path.write_text(content,encoding='utf-8')
    return path

def _patch_object(obj, content, fmt, filename='replacement'):
    typ=type_name(obj)
    if fmt=='txt' and typ=='TextAsset':
        asset=obj.parse_as_object()
        asset.m_Script=content
        asset.save()
        return
    try:
        data=json.loads(content)
    except json.JSONDecodeError as e:
        raise ValueError(f'{filename}: JSON غير صالح عند السطر {e.lineno}: {e.msg}')
    if not isinstance(data,dict):
        raise ValueError('يجب أن يكون JSON من نوع object.')
    obj.patch(data)

def _parse_ids(s):
    ids=[]
    for x in re.split(r'[\s,;]+',(s or '').strip()):
        if x:
            n=int(x)
            if n not in ids:
                ids.append(n)
    if not ids or len(ids)>MAX_BATCH:
        raise ValueError(f'أدخل من 1 إلى {MAX_BATCH} PathID.')
    return ids

def _false_true(v):
    n=0
    if isinstance(v,dict):
        for k,x in list(v.items()):
            if x is False:
                v[k]=True
                n+=1
            elif isinstance(x,str) and x.casefold()=='false':
                v[k]='true'
                n+=1
            else:
                n+=_false_true(x)
    elif isinstance(v,list):
        for i,x in enumerate(v):
            if x is False:
                v[i]=True
                n+=1
            elif isinstance(x,str) and x.casefold()=='false':
                v[i]='true'
                n+=1
            else:
                n+=_false_true(x)
    return n

AVATAR_BONE_REPLACEMENTS={
    -9165109095992080675:{
        'bone_Head':'bone_Neck',
        'bone_Hips_Dummy':'bone_Head',
        'bone_Spine':'bone_Head',
        'bone_Spine1':'bone_Head'
    },
    2680591970127643204:{
        'bone_Head':'bone_Neck',
        'bone_Spine':'bone_Head',
        'bone_Spine1':'bone_Head'
    }
}

def _replace_bones(v,mapping,counts):
    if isinstance(v,dict):
        for k,x in list(v.items()):
            v[k]=_replace_bones(x,mapping,counts)
    elif isinstance(v,list):
        for i,x in enumerate(v):
            v[i]=_replace_bones(x,mapping,counts)
    elif isinstance(v,str):
        pat=re.compile('|'.join(re.escape(k) for k in sorted(mapping,key=len,reverse=True)))
        def sub(m):
            counts[m.group()]=counts.get(m.group(),0)+1
            return mapping[m.group()]
        return pat.sub(sub,v)
    return v

def workspace():
    token = session.get("workspace")
    if not token or not re.fullmatch(r"[a-f0-9]{48}", token):
        return None
    path = (ROOT / token).resolve()
    if path.parent != ROOT.resolve() or not path.is_dir():
        return None
    return path

def csrf_ok():
    return bool(session.get("csrf") and secrets.compare_digest(
        session["csrf"], request.form.get("csrf", "")))

def login_required(fn):
    @wraps(fn)
    def wrapped(*args, **kwargs):
        if not session.get("authenticated"):
            return redirect(url_for("login"))
        return fn(*args, **kwargs)
    return wrapped

def require_csrf():
    if not csrf_ok():
        abort(400, "انتهت صلاحية الطلب. حدّث الصفحة وحاول مجدداً.")

def current_file():
    folder = workspace()
    name = session.get("filename")
    if not folder or not name:
        return None
    path = (folder / name).resolve()
    if path.parent != folder.resolve() or not path.is_file():
        return None
    return path

def load_env():
    path = current_file()
    if not path:
        raise ValueError("ارفع ملف Unity أولاً.")
    return ArisuFxPy.load(str(path))

def type_name(obj):
    try:
        return obj.type.name
    except Exception:
        return "Unknown"

def obj_name(obj):
    try:
        return str(obj.peek_name() or "—")
    except Exception:
        return "—"

def find_obj(env, pid):
    return next((o for o in env.objects if int(o.path_id) == int(pid)), None)

def save_env(env, output):
    output.write_bytes(_serialize_environment(env, session.get('packer', 'original')))

def record(message, kind="info"):
    history = session.get("history", [])
    history.insert(0, {
        "message": str(message)[:180],
        "kind": kind,
        "time": time.strftime("%H:%M:%S")
    })
    session["history"] = history[:20]

@app.after_request
def security_headers(response):
    response.headers["X-Content-Type-Options"] = "nosniff"
    response.headers["X-Frame-Options"] = "DENY"
    response.headers["Referrer-Policy"] = "same-origin"
    response.headers["Permissions-Policy"] = "camera=(), microphone=(), geolocation=()"
    return response

@app.route("/", methods=["GET", "POST"])
def login():
    if session.get("authenticated"):
        return redirect(url_for("dashboard"))
    if not session.get("csrf"):
        session["csrf"] = secrets.token_urlsafe(24)
    if request.method == "POST":
        require_csrf()
        if not SITE_PASSWORD:
            flash("لم يتم ضبط SITE_PASSWORD في إعدادات Render.", "error")
        elif secrets.compare_digest(request.form.get("password", ""), SITE_PASSWORD):
            session.clear()
            session["authenticated"] = True
            session["csrf"] = secrets.token_urlsafe(24)
            session.permanent = True
            return redirect(url_for("dashboard"))
        else:
            flash("كلمة المرور غير صحيحة.", "error")
    return render_template("login.html", csrf=session["csrf"])

@app.route("/dashboard")
@login_required
def dashboard():
    path = current_file()
    objects, total, page, pages = [], 0, 1, 1
    query = request.args.get("q", "").strip()[:100]
    sort = request.args.get("sort", "original")
    try:
        page = max(1, int(request.args.get("page", "1")))
    except ValueError:
        page = 1
    if path:
        try:
            env = load_env()
            all_objects = []
            for obj in env.objects:
                pid = int(obj.path_id)
                typ, name = type_name(obj), obj_name(obj)
                if query and query.casefold() not in f"{pid} {typ} {name}".casefold():
                    continue
                all_objects.append({
                    "path_id": pid,
                    "type_name": typ,
                    "name": name
                })
            if sort == "path_asc":
                all_objects.sort(key=lambda x: x["path_id"])
            elif sort == "path_desc":
                all_objects.sort(key=lambda x: x["path_id"], reverse=True)
            elif sort == "type":
                all_objects.sort(key=lambda x: (x["type_name"].casefold(), x["path_id"]))
            elif sort == "name":
                all_objects.sort(key=lambda x: (x["name"].casefold(), x["path_id"]))
            total = len(all_objects)
            pages = max(1, (total + PAGE_SIZE - 1) // PAGE_SIZE)
            page = min(page, pages)
            start = (page - 1) * PAGE_SIZE
            objects = all_objects[start:start + PAGE_SIZE]
        except Exception as exc:
            flash("تعذرت قراءة قائمة الكائنات: " + str(exc)[:220], "error")
    return render_template(
        "dashboard.html",
        filename=session.get("filename"),
        file_size=(path.stat().st_size if path and path.exists() else 0),
        objects=objects,
        total=total,
        page=page,
        pages=pages,
        query=query,
        sort=sort,
        history=session.get("history", []),
        csrf=session.get("csrf"),
        current_packer=session.get("packer", "original"),
        session_exports=session.get("exports", []),
        export_items=session.get("export_items", [])
    )

@app.post("/upload")
@login_required
def upload():
    require_csrf()
    f = request.files.get("file")
    if not f or not f.filename:
        flash("اختر ملفاً أولاً.", "error")
        return redirect(url_for("dashboard"))
    name = secure_filename(f.filename)
    if not name:
        flash("تعذر قراءة اسم الملف. اختر الملف مرة أخرى.", "error")
        return redirect(url_for("dashboard"))
    old = workspace()
    if old:
        shutil.rmtree(old, ignore_errors=True)
    token = secrets.token_hex(24)
    folder = ROOT / token
    folder.mkdir(parents=True, exist_ok=True)
    target = folder / name
    f.save(target)
    try:
        env = ArisuFxPy.load(str(target))
        count = len(env.objects)
    except Exception as exc:
        shutil.rmtree(folder, ignore_errors=True)
        flash("فشلت قراءة الملف: " + str(exc)[:350], "error")
        return redirect(url_for("dashboard"))
    session["workspace"] = token
    session["filename"] = name
    session["history"] = []
    session["exports"] = []
    session["export_items"] = []
    record(f"تم رفع {name} وقراءة {count} كائن.")
    flash(f"تمت قراءة الملف بنجاح — {count} كائن.", "success")
    return redirect(url_for("dashboard"))

@app.post("/clear-current")
@login_required
def clear_current():
    require_csrf()
    folder = workspace()
    if folder:
        shutil.rmtree(folder, ignore_errors=True)
    for key in ("workspace", "filename", "history", "exports", "export_items", "download_tokens"):
        session.pop(key, None)
    record("تم إغلاق الملف الحالي.", "info")
    flash("تم إغلاق الملف. يمكنك اختيار ملف جديد.", "success")
    return redirect(url_for("dashboard"))

@app.route("/object/<signed_int:path_id>")
@login_required
def object_view(path_id):
    try:
        env = load_env()
        obj = find_obj(env, path_id)
        if obj is None:
            raise ValueError("PathID غير موجود.")
        typ = type_name(obj)
        data = obj.parse_as_dict()
        if not isinstance(data, dict):
            raise ValueError("هذا النوع لا يرجع بيانات قابلة للتحرير.")
        edit_text_json = json.dumps(data, ensure_ascii=False, indent=2, default=str)
        edit_text_txt = edit_text_json
        edit_format = "json"
        if typ == "TextAsset":
            asset = obj.parse_as_object()
            value = getattr(asset, "m_Script", None)
            if value is None:
                raise ValueError("m_Script غير موجود في TextAsset.")
            edit_text_txt = value.decode("utf-8", "replace") if isinstance(value, bytes) else str(value)
            edit_format = "txt"
        return render_template(
            "object.html",
            path_id=path_id,
            typ=typ,
            name=obj_name(obj),
            edit_text=edit_text_txt if edit_format == "txt" else edit_text_json,
            edit_text_json=edit_text_json,
            edit_text_txt=edit_text_txt,
            edit_format=edit_format,
            csrf=session.get("csrf")
        )
    except Exception as exc:
        flash(str(exc)[:350], "error")
        return redirect(url_for("dashboard"))

@app.post("/object/<signed_int:path_id>/edit")
@login_required
def edit_object(path_id):
    require_csrf()
    try:
        env = load_env()
        obj = find_obj(env, path_id)
        if obj is None:
            raise ValueError("PathID غير موجود.")
        edit_format = request.form.get("format", "json").lower()
        edit_text = request.form.get("edit_data", "")
        if edit_format == "txt" and type_name(obj) == "TextAsset":
            asset = obj.parse_as_object()
            asset.m_Script = edit_text
            asset.save()
        elif edit_format in ("txt", "json"):
            data = json.loads(edit_text)
            if not isinstance(data, dict):
                raise ValueError("يجب أن يحتوي TXT/JSON على بنية object صالحة لهذا النوع.")
            obj.patch(data)
        else:
            raise ValueError("اختر صيغة TXT أو JSON.")
        folder = workspace()
        source = current_file()
        output = folder / f"{source.stem}_EDITED{source.suffix}"
        save_env(env, output)
        session["filename"] = output.name
        record(f"تم تعديل وحفظ PathID {path_id}.", "success")
        flash("تم تطبيق التعديل وحفظ نسخة جديدة. الملف الأصلي لم يُستبدل.", "success")
    except json.JSONDecodeError as exc:
        flash(f"JSON غير صالح — السطر {exc.lineno}: {exc.msg}", "error")
        return redirect(url_for("object_view", path_id=path_id))
    except Exception as exc:
        flash("فشل التعديل: " + str(exc)[:350], "error")
        return redirect(url_for("object_view", path_id=path_id))
    return redirect(url_for("dashboard"))

@app.post("/replace")
@login_required
def replace_one():
    require_csrf()
    try:
        pid = int(request.form.get("path_id", "").strip())
        f = request.files.get("replacement")
        if not f or not f.filename:
            raise ValueError("اختر ملف JSON أو TXT المعدّل.")
        env = load_env()
        obj = find_obj(env, pid)
        if obj is None:
            raise ValueError("PathID غير موجود.")
        content = f.read()
        if len(content) > 10 * 1024 * 1024:
            raise ValueError("ملف التعديل أكبر من 10MB.")
        text = content.decode("utf-8-sig")
        ext = Path(secure_filename(f.filename)).suffix.lower()
        fmt = request.form.get("format", ext.lstrip(".")).lower()
        if ext not in (".txt", ".json") or fmt not in ("txt", "json"):
            raise ValueError("اختر صيغة TXT أو JSON وارفع ملفاً بهذه الصيغة.")
        if fmt == "txt" and type_name(obj) == "TextAsset":
            asset = obj.parse_as_object()
            asset.m_Script = text
            asset.save()
        else:
            data = json.loads(text)
            if not isinstance(data, dict):
                raise ValueError("يجب أن يحتوي الملف على JSON object.")
            obj.patch(data)
        folder, source = workspace(), current_file()
        output = folder / f"{source.stem}_REPLACED_{pid}{source.suffix}"
        save_env(env, output)
        session["filename"] = output.name
        record(f"تم استبدال PathID {pid}.", "success")
        flash(f"نجح الاستبدال وحُفظت نسخة جديدة: {output.name}", "success")
    except Exception as exc:
        flash("تعذر الاستبدال: " + str(exc)[:350], "error")
    return redirect(url_for("dashboard"))

@app.post("/batch-replace")
@login_required
def batch_replace():
    require_csrf()
    try:
        scope = request.form.get("scope", "ids")
        env = load_env()

        if scope == "ids":
            ids = _parse_ids(request.form.get("path_ids", ""))
        elif scope == "all":
            ids = [int(o.path_id) for o in env.objects]
        elif scope == "type":
            value = request.form.get("value", "").strip().casefold()
            if not value:
                raise ValueError("أدخل اسم Type.")
            ids = [
                int(o.path_id) for o in env.objects
                if type_name(o).casefold() == value
            ]
        elif scope == "name":
            value = request.form.get("value", "").strip().casefold()
            if not value:
                raise ValueError("أدخل اسم Name.")
            ids = [
                int(o.path_id) for o in env.objects
                if obj_name(o).casefold() == value
            ]
        else:
            raise ValueError("نطاق التعديل غير معروف.")

        if not ids or len(ids) > MAX_BATCH:
            raise ValueError(
                f"عدد العناصر يجب أن يكون من 1 إلى {MAX_BATCH}. "
                f"تم العثور على {len(ids)}."
            )

        f = request.files.get("replacement")
        if not f or not f.filename:
            raise ValueError("اختر ملف JSON أو TXT.")

        text = f.read().decode("utf-8-sig")
        ext = Path(secure_filename(f.filename)).suffix.lower()
        fmt = request.form.get("format", ext.lstrip(".")).lower()

        if ext not in (".txt", ".json") or fmt not in ("txt", "json"):
            raise ValueError("اختر صيغة TXT أو JSON وارفع ملفاً بهذه الصيغة.")

        objects = {int(o.path_id): o for o in env.objects}
        ok, failed = [], []

        parsed = None
        if fmt == "json":
            parsed = json.loads(text)
            if not isinstance(parsed, dict):
                raise ValueError("ملف JSON يجب أن يحتوي object.")

        for pid in ids:
            obj = objects.get(pid)

            if obj is None:
                failed.append(f"{pid}: غير موجود")
                continue

            try:
                if type_name(obj) == "TextAsset" and fmt == "txt":
                    asset = obj.parse_as_object()
                    asset.m_Script = text
                    asset.save()
                else:
                    if fmt == "txt":
                        data = json.loads(text)
                    else:
                        data = json.loads(json.dumps(parsed))

                    if not isinstance(data, dict):
                        raise ValueError("الملف يجب أن يحتوي JSON object.")

                    obj.patch(data)

                ok.append(pid)

            except Exception as exc:
                failed.append(f"{pid}: {str(exc)[:120]}")

        if not ok:
            raise ValueError(
                "لم ينجح استبدال أي عنصر. " + " | ".join(failed[:8])
            )

        folder, source = workspace(), current_file()
        output = folder / f"{source.stem}_BATCH_{len(ok)}{source.suffix}"

        save_env(env, output)
        session["filename"] = output.name

        record(
            f"استبدال جماعي: {len(ok)} نجاح، {len(failed)} فشل.",
            "success"
        )

        flash(
            f"نجح: {len(ok)} — فشل: {len(failed)}. تم حفظ نسخة جديدة. "
            + " | ".join(failed[:5]),
            "success"
        )

    except Exception as exc:
        flash("تعذر الاستبدال الجماعي: " + str(exc)[:450], "error")

    return redirect(url_for("dashboard"))

@app.post("/download-dump")
@login_required
def download_dump():
    require_csrf()
    try:
        pid = int(request.form.get("path_id", "").strip())
        env = load_env()
        obj = find_obj(env, pid)
        if obj is None:
            raise ValueError("PathID غير موجود.")
        folder = workspace()
        fmt = request.form.get('format', 'json').lower()
        if fmt not in ('json', 'txt'):
            raise ValueError('اختر TXT أو JSON.')
        output = _export_object(obj, fmt, folder)
        return download_response(output)
    except Exception as exc:
        flash("تعذر استخراج العنصر: " + str(exc)[:300], "error")
        return redirect(url_for("dashboard"))

@app.post("/download-current")
@login_required
def download_current():
    require_csrf()
    path = current_file()
    if not path:
        flash("لا يوجد ملف جاهز للتنزيل.", "error")
        return redirect(url_for("dashboard"))
    return download_response(path)

@app.post('/export')
@login_required
def export_objects():
    require_csrf()
    try:
        fmt=request.form.get('format','json').lower()
        scope=request.form.get('scope','ids')
        if fmt not in ('txt','json'):
            raise ValueError('اختر TXT أو JSON.')
        env=load_env()
        objects=list(env.objects)
        if scope=='ids':
            wanted=set(_parse_ids(request.form.get('path_ids','')))
            chosen=[o for o in objects if int(o.path_id) in wanted]
        elif scope=='type':
            value=request.form.get('value','').strip().casefold()
            if not value:
                raise ValueError('أدخل Type للتصفية.')
            chosen=[o for o in objects if type_name(o).casefold()==value]
        elif scope=='name':
            value=request.form.get('value','').strip().casefold()
            if not value:
                raise ValueError('أدخل Name للتصفية.')
            chosen=[o for o in objects if obj_name(o).casefold()==value]
        elif scope=='all':
            chosen=objects
        else:
            raise ValueError('نطاق الاستخراج غير معروف.')
        if not chosen:
            raise ValueError('لم يتم العثور على عناصر مطابقة.')
        folder=workspace()
        archive=folder/'CHIKO_EXPORT.zip'
        ok=[]
        failed=[]
        with zipfile.ZipFile(archive,'w',zipfile.ZIP_DEFLATED) as z:
            for obj in chosen:
                try:
                    p=_export_object(obj,fmt,folder)
                    z.write(p,p.name)
                    p.unlink(missing_ok=True)
                    ok.append(obj)
                except Exception as exc:
                    failed.append((int(obj.path_id),str(exc)[:180]))
        if not ok:
            archive.unlink(missing_ok=True)
            raise ValueError('لم ينجح استخراج أي عنصر: '+' | '.join(f'{pid}: {err}' for pid,err in failed[:10]))
        exported = session.get('exports', [])
        exported.insert(0, {
            "count": len(ok),
            "format": fmt.upper(),
            "scope": scope,
            "file": archive.name,
            "time": time.strftime("%H:%M:%S")
        })
        session['exports'] = exported[:20]
        items = session.get('export_items', [])
        for obj in ok:
            items.insert(0, {
                "path_id": int(obj.path_id),
                "type": type_name(obj),
                "name": obj_name(obj),
                "format": fmt.upper()
            })
        session['export_items'] = items[:100]
        record(f'استخراج {len(ok)} عنصر بصيغة {fmt.upper()}، وتعذر {len(failed)}.','success')
        if failed:
            flash(f'تم استخراج {len(ok)} عنصر، وتعذر استخراج {len(failed)}. راجع السجل.','error')
        return download_response(archive)
    except Exception as e:
        flash('فشل الاستخراج: '+str(e)[:400],'error')
        return redirect(url_for('dashboard'))

@app.post('/replace-pairs')
@login_required
def replace_pairs_web():
    require_csrf()
    try:
        fmt=request.form.get('format','json')
        up=request.files.get('archive')
        if fmt not in ('txt','json') or not up:
            raise ValueError('اختر ZIP وامتداد TXT أو JSON.')
        env=load_env()
        folder=workspace()
        temp=folder/'incoming_replace.zip'
        up.save(temp)
        scope=request.form.get('scope','all')
        if scope=='ids':
            selected=set(_parse_ids(request.form.get('path_ids','')))
        elif scope=='type':
            value=request.form.get('value','').strip().casefold()
            if not value:
                raise ValueError('أدخل Type للتصفية.')
            selected={int(o.path_id) for o in env.objects if type_name(o).casefold()==value}
        elif scope=='name':
            value=request.form.get('value','').strip().casefold()
            if not value:
                raise ValueError('أدخل Name للتصفية.')
            selected={int(o.path_id) for o in env.objects if obj_name(o).casefold()==value}
        elif scope=='all':
            selected={int(o.path_id) for o in env.objects}
        else:
            raise ValueError('نطاق العناصر غير معروف.')
        if not selected:
            raise ValueError('لم يتم العثور على عناصر مطابقة للنطاق المحدد.')
        ok=[]
        failed=[]
        objs={int(o.path_id):o for o in env.objects if int(o.path_id) in selected}
        with zipfile.ZipFile(temp) as z:
            members=[m for m in z.infolist() if not m.is_dir()]
            if len(members)>5000 or sum(x.file_size for x in members)>500*1024*1024:
                raise ValueError('ZIP يتجاوز حدود الأمان.')
            for m in members:
                base=Path(m.filename).name
                if Path(base).suffix.lower()!=('.'+fmt):
                    continue
                stem=Path(base).stem
                match=re.match(r'^(?:CHIKO|OUSIM)_(-?\d+)(?:_|$)',stem,re.I)
                try:
                    pid=int(match.group(1)) if match else int(stem)
                except:
                    failed.append(base+': اسم الملف لا يحتوي PathID')
                    continue
                obj=objs.get(pid)
                if obj is None:
                    failed.append(str(pid)+': غير موجود')
                    continue
                try:
                    _patch_object(obj,z.read(m).decode('utf-8-sig'),fmt,base)
                    ok.append(pid)
                except Exception as e:
                    failed.append(str(pid)+': '+str(e)[:180])
        if not ok:
            raise ValueError('لم ينجح أي استبدال. '+' | '.join(failed[:8]))
        source=current_file()
        out=folder/f'{source.stem}_PAIRS{source.suffix}'
        save_env_packed(env,out,session.get('packer','original'))
        session['filename']=out.name
        record(f'استبدال ملفات متعددة: {len(ok)} نجاح، {len(failed)} فشل.','success')
        flash(f'نجح {len(ok)} — فشل {len(failed)}. '+ ' | '.join(failed[:5]),'success')
    except Exception as e:
        flash('فشل الاستبدال المتعدد: '+str(e)[:500],'error')
    return redirect(url_for('dashboard'))

@app.post('/tool')
@login_required
def special_tool():
    require_csrf()
    try:
        action=request.form.get('action')
        env=load_env()
        folder=workspace()
        source=current_file()
        if action in ('shader_scan', 'shader_scan_optional'):
            color = request.form.get('shader_color', '').strip().lower()
            filename = SHADER_COLOR_FILES.get(color)
            if not filename:
                raise ValueError('اختر لون كشف صحيحاً.')

            optional_mode = action == 'shader_scan_optional'
            target_ids = OPTIONAL_SHADER_SCAN_PATH_IDS if optional_mode else SHADER_SCAN_PATH_IDS
            objects = {int(o.path_id): o for o in env.objects}
            missing = [pid for pid in target_ids if pid not in objects]
            if missing:
                raise ValueError('PathID غير موجودة داخل الملف: ' + ', '.join(map(str, missing)))

            url = SHADER_TEMPLATE_BASE + filename
            req = urllib.request.Request(url, headers={'User-Agent': 'CHIKO-UABE/1.0'})
            try:
                with urllib.request.urlopen(req, timeout=25) as response:
                    raw = response.read(2 * 1024 * 1024 + 1)
            except Exception as fetch_error:
                raise ValueError('تعذر جلب ملف اللون من GitHub: ' + str(fetch_error)[:180])
            if len(raw) > 2 * 1024 * 1024:
                raise ValueError('ملف اللون أكبر من الحجم المسموح.')
            template = raw.decode('utf-8-sig')
            parsed = json.loads(template)
            if not isinstance(parsed, dict):
                raise ValueError('ملف اللون يجب أن يحتوي JSON object.')

            # The standard tool targets Shader objects; OPTIONAL targets are not restricted to Shader type.
            if not optional_mode:
                for pid in target_ids:
                    if type_name(objects[pid]).casefold() != 'shader':
                        raise ValueError(f'العنصر {pid} ليس Shader بل {type_name(objects[pid])}.')
            for pid in target_ids:
                objects[pid].patch(json.loads(json.dumps(parsed)))

            mode_name = 'OPTIONAL' if optional_mode else 'STANDARD'
            prefix = 'OPTIONAL' if optional_mode else 'SHADER_SCAN_STANDARD'
            out = folder / f'{source.stem}_{prefix}_{color.upper()}{source.suffix}'
            save_env_packed(env, out, session.get('packer', 'original'))
            session['filename'] = out.name
            msg = (f'تم تنفيذ OPTIONAL باللون {color}: تم استبدال {len(target_ids)} عناصر.'
                   if optional_mode else
                   f'تم صنع كشف أماكن Shader باللون {color}: تم استبدال {len(target_ids)} عناصر.')
            record(msg, 'success')
            flash(msg + ' تم حفظ نسخة جديدة.', 'success')
            return redirect(url_for('dashboard'))
        elif action=='meshcollider':
            matched=changed=values=0
            for obj in env.objects:
                if type_name(obj).casefold()!='meshcollider':
                    continue
                matched+=1
                data=obj.parse_as_dict()
                if not isinstance(data,dict):
                    continue
                n=_false_true(data)
                if n:
                    obj.patch(data)
                    changed+=1
                    values+=n
            if not changed:
                raise ValueError(f'لم تتغير قيم. عناصر MeshCollider: {matched}.')
            msg=f'MeshCollider: {matched} عنصر، {changed} عنصر تغير، {values} قيمة.'
        elif action=='avatar':
            objs={int(o.path_id):o for o in env.objects}
            total=0
            for pid,mapping in AVATAR_BONE_REPLACEMENTS.items():
                obj=objs.get(pid)
                if obj is None:
                    raise ValueError(f'PathID المطلوب غير موجود: {pid}')
                data=obj.parse_as_dict()
                counts={}
                _replace_bones(data,mapping,counts)
                n=sum(counts.values())
                if not n:
                    raise ValueError(f'لم توجد أسماء العظام المطلوبة في PathID {pid}.')
                obj.patch(data)
                total+=n
            msg=f'تمت معالجة Avatar: {total} استبدال نصي.'
        else:
            raise ValueError('الأداة غير معروفة.')
        out=folder/f'{source.stem}_{action.upper()}{source.suffix}'
        save_env_packed(env,out,session.get('packer','original'))
        session['filename']=out.name
        record(msg,'success')
        flash(msg+' تم حفظ نسخة جديدة.','success')
    except Exception as e:
        flash('تعذر تنفيذ الأداة: '+str(e)[:500],'error')
    return redirect(url_for('dashboard'))

@app.post('/zip-text')
@login_required
def zip_text_replace():
    require_csrf()
    try:
        up=request.files.get('archive')
        search=request.form.get('search','')
        replacement=request.form.get('replacement','')
        if not up or not search:
            raise ValueError('ارفع ZIP وأدخل النص المطلوب البحث عنه.')
        folder=workspace()
        inp=folder/'text_input.zip'
        up.save(inp)
        out=folder/'TEXT_REPLACED.zip'
        changed=total=0
        with zipfile.ZipFile(inp) as zin, zipfile.ZipFile(out,'w',zipfile.ZIP_DEFLATED) as zout:
            infos=zin.infolist()
            if len(infos)>5000 or sum(i.file_size for i in infos)>500*1024*1024:
                raise ValueError('ZIP يتجاوز حدود الأمان.')
            for info in infos:
                data=zin.read(info.filename)
                if not info.is_dir() and Path(info.filename).suffix.lower()=='.txt':
                    try:
                        txt=data.decode('utf-8-sig')
                    except UnicodeDecodeError:
                        txt=None
                    if txt is not None:
                        n=txt.count(search)
                        if n:
                            data=txt.replace(search,replacement).encode('utf-8')
                            changed+=1
                            total+=n
                zout.writestr(info,data)
        if not changed:
            out.unlink(missing_ok=True)
            raise ValueError('لم يتم العثور على النص في ملفات TXT.')
        record(f'استبدال نص داخل ZIP: {changed} ملف، {total} مرة.','success')
        return download_response(out)
    except Exception as e:
        flash('فشل تعديل ZIP: '+str(e)[:400],'error')
        return redirect(url_for('dashboard'))

@app.post('/packer')
@login_required
def set_packer():
    require_csrf()
    p=request.form.get('packer','original')
    if p not in PACKERS:
        flash('طريقة الضغط غير معروفة.','error')
    else:
        session['packer']=p
        record('طريقة الحفظ التالية: '+p,'success')
        flash('تم اختيار طريقة الحفظ: '+p,'success')
    return redirect(url_for('dashboard'))

@app.post("/compress-current")
@login_required
def compress_current():
    require_csrf()
    try:
        env = load_env()
        source = current_file()
        if not source:
            raise ValueError("ارفع ملف Unity أولاً.")
        packer = request.form.get("packer", session.get("packer", "original")).lower()
        if packer not in PACKERS:
            raise ValueError("طريقة الضغط غير معروفة.")
        session["packer"] = packer
        output = workspace() / f"{source.stem}_{packer.upper()}_SAVED{source.suffix}"
        save_env_packed(env, output, packer)
        session["filename"] = output.name
        record(f"تم ضغط وحفظ الملف بطريقة {packer}.", "success")
        flash(f"تم ضغط الملف وحفظ نسخة جديدة بطريقة {packer}.", "success")
        return download_response(output)
    except Exception as exc:
        flash("فشل الضغط والحفظ: " + str(exc)[:350], "error")
        return redirect(url_for("dashboard"))

@app.post("/logout")
@login_required
def logout():
    folder = workspace()
    if folder:
        shutil.rmtree(folder, ignore_errors=True)
    session.clear()
    return redirect(url_for("login"))

@app.errorhandler(413)
def too_large(_):
    return "حجم الملف يتجاوز الحد الأقصى (100MB).", 413

def download_response(path):
    folder = workspace()
    path = Path(path).resolve()
    if not folder or path.parent != folder.resolve() or not path.is_file():
        raise ValueError("ملف التنزيل غير موجود.")
    token = secrets.token_urlsafe(24)
    downloads = session.get("download_tokens", {})
    downloads[token] = path.name
    session["download_tokens"] = dict(list(downloads.items())[-10:])
    return redirect(url_for("download_file", token=token), code=303)

# ===============================
# CHIKO HEX EDITOR
# ===============================

HEX_PAGE_SIZE = 256
HEX_MAX_PATCH_BYTES = 4 * 1024 * 1024

@app.get("/hex-editor")
@login_required
def hex_editor():
    path = current_file()
    if not path:
        flash("ارفع ملف Unity أولاً.", "error")
        return redirect(url_for("dashboard"))
    return render_template(
        "hex_editor.html",
        filename=path.name,
        file_size=path.stat().st_size,
        csrf=session.get("csrf"),
    )

@app.get("/hex-data")
@login_required
def hex_data():
    path = current_file()
    if not path:
        abort(404)
    try:
        offset = max(0, int(request.args.get("offset", "0")))
        length = min(1024, max(16, int(request.args.get("length", str(HEX_PAGE_SIZE)))))
    except ValueError:
        abort(400)
    size = path.stat().st_size
    if offset > size:
        abort(416)
    with path.open("rb") as stream:
        stream.seek(offset)
        raw = stream.read(length)
    return {
        "offset": offset,
        "size": size,
        "data": raw.hex(),
        "filename": path.name,
    }

@app.post("/hex-save")
@login_required
def hex_save():
    require_csrf()
    path = current_file()
    folder = workspace()
    if not path or not folder:
        abort(404)
    try:
        payload = json.loads(request.form.get("patches", "[]"))
        if not isinstance(payload, list) or not payload:
            raise ValueError("لا توجد تعديلات لحفظها.")
        if len(payload) > 10000:
            raise ValueError("عدد التعديلات كبير جداً.")
        patches = []
        total = 0
        size = path.stat().st_size
        for item in payload:
            if not isinstance(item, dict):
                raise ValueError("بيانات التعديل غير صالحة.")
            offset = int(item.get("offset", -1))
            raw_hex = str(item.get("hex", ""))
            if not re.fullmatch(r"(?:[0-9a-fA-F]{2})+", raw_hex):
                raise ValueError("صيغة HEX غير صالحة.")
            raw = bytes.fromhex(raw_hex)
            if offset < 0 or offset + len(raw) > size:
                raise ValueError("عنوان التعديل خارج حدود الملف.")
            total += len(raw)
            patches.append((offset, raw))
        if total > HEX_MAX_PATCH_BYTES:
            raise ValueError("حجم التعديلات يتجاوز الحد المسموح.")
        patches.sort(key=lambda x: x[0])
        for previous, current in zip(patches, patches[1:]):
            if previous[0] + len(previous[1]) > current[0]:
                raise ValueError("توجد تعديلات متداخلة.")
        version = int(session.get("hex_version", 0)) + 1
        output = folder / f"{path.stem}_HEX_{version}{path.suffix}"
        shutil.copy2(path, output)
        with output.open("r+b") as stream:
            for offset, raw in patches:
                stream.seek(offset)
                stream.write(raw)
        session["filename"] = output.name
        session["hex_version"] = version
        record(f"تم حفظ {total} بايت عبر Hex Editor.", "success")
        return {
            "ok": True,
            "filename": output.name,
            "size": output.stat().st_size,
            "changed_bytes": total
        }
    except (ValueError, TypeError, json.JSONDecodeError) as exc:
        return {"ok": False, "error": str(exc)}, 400
    except Exception as exc:
        return {"ok": False, "error": "تعذر حفظ تعديلات HEX: " + str(exc)[:220]}, 500

@app.get("/hex-search")
@login_required
def hex_search():
    path = current_file()
    if not path:
        abort(404)
    mode = request.args.get("mode", "hex")
    query = request.args.get("q", "")
    width = request.args.get("width", "4")
    endian = request.args.get("endian", "little")
    try:
        if mode in ("hex", "hex_constant"):
            compact = re.sub(r"[\s,:_-]", "", query)
            if not compact or len(compact) % 2 or not re.fullmatch(r"[0-9a-fA-F]+", compact):
                raise ValueError("أدخل قيمة HEX صحيحة، مثل: 4D 5A 90.")
            needle = bytes.fromhex(compact)
        elif mode == "string":
            if not query:
                raise ValueError("أدخل النص المطلوب البحث عنه.")
            needle = query.encode("utf-8")
        elif mode in ("dec", "oct"):
            w = int(width)
            if w not in (1, 2, 4, 8):
                raise ValueError("اختر طول 1 أو 2 أو 4 أو 8 بايت.")
            base = 10 if mode == "dec" else 8
            value = int(query.strip(), base)
            needle = value.to_bytes(w, byteorder=endian, signed=False)
        elif mode in ("float", "double"):
            import struct
            fmt = ("<" if endian == "little" else ">") + ("f" if mode == "float" else "d")
            needle = struct.pack(fmt, float(query))
        else:
            raise ValueError("نوع البحث غير معروف.")
        if not needle:
            raise ValueError("قيمة البحث فارغة.")
        hits = []
        overlap = max(len(needle) - 1, 0)
        chunk_size = 1024 * 1024
        position = 0
        carry = b""
        with path.open("rb") as stream:
            while True:
                block = stream.read(chunk_size)
                if not block:
                    break
                data = carry + block
                base_offset = position - len(carry)
                start = 0
                while True:
                    found = data.find(needle, start)
                    if found < 0:
                        break
                    absolute = base_offset + found
                    if absolute >= 0:
                        hits.append(absolute)
                    start = found + 1
                carry = data[-overlap:] if overlap else b""
                position += len(block)
        previews = []
        with path.open("rb") as stream:
            for hit in hits:
                stream.seek(max(0, hit - 28))
                sample = stream.read(len(needle) + 56)
                preview = sample.decode("utf-8", errors="replace")
                preview = "".join(ch if ch.isprintable() else "·" for ch in preview)
                previews.append({"offset": hit, "preview": preview})
        return {
            "ok": True,
            "matches": hits,
            "previews": previews,
            "truncated": False,
            "count": len(hits),
            "needle": needle.hex()
        }
    except (ValueError, OverflowError, UnicodeError) as exc:
        return {"ok": False, "error": str(exc)}, 400

@app.post("/hex-replace")
@login_required
def hex_replace():
    """
    استبدال بايتات داخل نسخة جديدة:
    - إذا كان البديل أقصر: يكمل بصفر 00 حتى طول النص الأصلي.
    - إذا كان أطول: يكتب فوق البايتات المجاورة ثم يضيف 00 00 00.
    - لا يتم تحريك البيانات ولا يتغير حجم الملف.
    """
    require_csrf()
    path = current_file()
    folder = workspace()
    if not path or not folder:
        abort(404)

    try:
        needle_hex = re.sub(r"[\s,:_-]", "", request.form.get("needle", ""))
        replacement_hex = re.sub(r"[\s,:_-]", "", request.form.get("replacement", ""))

        if (
            not needle_hex or
            len(needle_hex) % 2 or
            not re.fullmatch(r"[0-9a-fA-F]+", needle_hex)
        ):
            raise ValueError("قيمة البحث غير صالحة.")

        if (
            not replacement_hex or
            len(replacement_hex) % 2 or
            not re.fullmatch(r"[0-9a-fA-F]+", replacement_hex)
        ):
            raise ValueError("قيمة الاستبدال غير صالحة.")

        needle = bytes.fromhex(needle_hex)
        replacement = bytes.fromhex(replacement_hex)

        if not needle or not replacement:
            raise ValueError("قيمة البحث أو الاستبدال فارغة.")

        # تكوين البايتات التي ستُكتب فعلياً.
        if len(replacement) < len(needle):
            write_data = replacement + (b"\x00" * (len(needle) - len(replacement)))
        elif len(replacement) > len(needle):
            write_data = replacement + b"\x00\x00\x00"
        else:
            write_data = replacement

        if len(write_data) > HEX_MAX_PATCH_BYTES:
            raise ValueError("حجم الاستبدال يتجاوز الحد المسموح.")

        replace_all = request.form.get("all", "0") == "1"
        offset_value = request.form.get("offset", "")
        size = path.stat().st_size

        if not replace_all:
            try:
                offset = int(offset_value)
            except (TypeError, ValueError):
                raise ValueError("حدد نتيجة بحث أولاً.")

            if offset < 0 or offset + len(write_data) > size:
                raise ValueError(
                    "لا توجد مساحة كافية في نهاية الملف لكتابة الاستبدال والأصفار الثلاثة."
                    if len(replacement) > len(needle)
                    else "موضع الاستبدال خارج حدود الملف."
                )

            with path.open("rb") as source:
                source.seek(offset)
                if source.read(len(needle)) != needle:
                    raise ValueError(
                        "النص في هذا الموضع لم يعد مطابقًا؛ أعد البحث ثم حاول مجددًا."
                    )

            matches = [offset]

        else:
            # جمع مواضع التطابق من الملف الأصلي قبل إجراء أي كتابة.
            candidates = []
            overlap = max(0, len(needle) - 1)
            carry = b""
            position = 0
            chunk_size = 1024 * 1024

            with path.open("rb") as source:
                while True:
                    block = source.read(chunk_size)
                    if not block:
                        break

                    data = carry + block
                    base = position - len(carry)
                    start = 0

                    while True:
                        found = data.find(needle, start)
                        if found < 0:
                            break

                        absolute = base + found
                        if absolute >= 0:
                            candidates.append(absolute)

                        start = found + 1

                    carry = data[-overlap:] if overlap else b""
                    position += len(block)

            if not candidates:
                raise ValueError("لم يتم العثور على النص المطلوب استبداله.")

            # منع تداخل مناطق الكتابة، وليس فقط تداخل النصوص الأصلية.
            matches = []
            last_write_end = -1

            for candidate in candidates:
                write_end = candidate + len(write_data)

                if candidate < last_write_end:
                    continue

                if write_end > size:
                    raise ValueError(
                        f"لا توجد مساحة كافية للاستبدال عند العنوان {candidate}."
                    )

                matches.append(candidate)
                last_write_end = write_end

            if not matches:
                raise ValueError("لم يتم العثور على مواضع صالحة للاستبدال.")

        total_write = len(matches) * len(write_data)
        if total_write > HEX_MAX_PATCH_BYTES:
            raise ValueError(
                "إجمالي حجم الاستبدال يتجاوز الحد المسموح. "
                "قلّل عدد النتائج أو استبدلها على دفعات."
            )

        # تحقق نهائي من كل موضع قبل إنشاء النسخة المعدلة.
        with path.open("rb") as source:
            for offset in matches:
                if offset < 0 or offset + len(write_data) > size:
                    raise ValueError(f"موضع الاستبدال خارج حدود الملف: {offset}.")

                source.seek(offset)
                if source.read(len(needle)) != needle:
                    raise ValueError(
                        f"تغيرت البيانات عند العنوان {offset}. أعد البحث قبل الاستبدال."
                    )

        version = int(session.get("hex_version", 0)) + 1
        output = folder / f"{path.stem}_HEX_{version}{path.suffix}"

        # إنشاء نسخة من الملف الأصلي ثم الكتابة فوق البيانات في مواضعها.
        shutil.copy2(path, output)

        with output.open("r+b") as stream:
            for offset in matches:
                stream.seek(offset)
                written = stream.write(write_data)
                if written != len(write_data):
                    raise IOError(f"لم تكتمل الكتابة عند العنوان {offset}.")

            stream.flush()
            os.fsync(stream.fileno())

        # التأكد أن حجم الملف لم يتغير.
        if output.stat().st_size != size:
            output.unlink(missing_ok=True)
            raise ValueError("تغير حجم الملف بشكل غير متوقع؛ تم إلغاء النسخة الناتجة.")

        session["filename"] = output.name
        session["hex_version"] = version

        record(
            f"تم استبدال {len(matches)} موضع عبر Hex Editor.",
            "success"
        )

        return {
            "ok": True,
            "filename": output.name,
            "count": len(matches),
            "size": output.stat().st_size,
            "written_bytes": total_write,
            "replacement_length": len(replacement),
            "write_length": len(write_data)
        }

    except (ValueError, TypeError) as exc:
        return {"ok": False, "error": str(exc)}, 400
    except Exception as exc:
        return {
            "ok": False,
            "error": "تعذر استبدال النص: " + str(exc)[:220]
        }, 500

@app.get("/file-download/<token>")
@login_required
def download_file(token):
    downloads = session.get("download_tokens", {})
    filename = downloads.get(token)

    if not filename:
        abort(404)

    folder = workspace()
    if not folder:
        abort(404)

    path = (folder / filename).resolve()

    if path.parent != folder.resolve() or not path.is_file():
        abort(404)

    return send_file(
        path,
        as_attachment=True,
        download_name=path.name
    )

if __name__ == "__main__":
    app.run(
        host="0.0.0.0",
        port=int(os.environ.get("PORT", "10000"))
    )