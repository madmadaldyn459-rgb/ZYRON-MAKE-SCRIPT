import os, re, json, secrets, shutil, urllib.request, zipfile, tempfile, io, copy
from pathlib import Path
from functools import wraps
import ArisuFxPy
from flask import Flask, request, redirect, url_for, session, flash, render_template, send_file, abort, jsonify
from werkzeug.utils import secure_filename

app = Flask(__name__)
app.secret_key = os.environ.get('SECRET_KEY') or secrets.token_hex(32)
app.config.update(MAX_CONTENT_LENGTH=100*1024*1024, SESSION_COOKIE_HTTPONLY=True,
                  SESSION_COOKIE_SAMESITE='Lax',
                  SESSION_COOKIE_SECURE=os.environ.get('COOKIE_SECURE','true').lower()=='true',
                  PERMANENT_SESSION_LIFETIME=60*60*8)
SITE_PASSWORD = os.environ.get('SITE_PASSWORD','')
ROOT = Path(os.environ.get('UPLOAD_DIR','/tmp/zyron_workspaces'))
ROOT.mkdir(parents=True, exist_ok=True)
SHADER_IDS = (-6752853195891321129, -3333330928057165289,
              -2201932135457296856, 839317541599106419,
              6276975003217442154)
OPTIONAL_SHADER_IDS = (-6752853195891321129, -723329848025175956,
                       -2201932135457296856, -3333330928057165289,
                       6276975003217442154, 839317541599106419)
COLOR_FILES = {'red':'red.txt','yellow':'yellow.txt','blue':'blue.txt',
               'coldblue':'coldblue.txt','green':'green.txt','purple':'purple.txt'}
TEMPLATE_BASE = 'https://raw.githubusercontent.com/madmadaldyn459-rgb/UABE/main/shader_colors/'

TEXT = {
'ar': {'logout':'خروج','tag':'ZYRON SCRIPT MAKER','title':'صنع كشف الأماكن','subtitle':'اختر نوع كشف الأماكن للبدء.','shader':'صنع كشف أماكن لـ SHADER','optional':'صنع كشف أماكن لـ OPTIONAL','shader_desc':'ارفع ملف Shader ثم اختر لون الكشف.','optional_desc':'ارفع ملف Optional ثم اختر لون الكشف.','upload_shader':'رفع ملف Shader','upload_optional':'رفع ملف Optional','choose_file':'اختيار الملف','no_file':'لم يتم اختيار ملف','color':'اختر لون الكشف','red':'أحمر','yellow':'أصفر','blue':'أزرق','coldblue':'أزرق بارد','green':'أخضر','purple':'بنفسجي','make':'ابدأ صنع كشف الأماكن','download':'تنزيل الملف المعدل','cancel':'إلغاء الملف','replace':'استبدال الملف','success':'تم صنع كشف أماكن بنجاح','failure':'فشل الصنع، تأكد من رفع الملف الصحيح.','file':'الملف الحالي','login_sub':'تسجيل الدخول إلى ZYRON','password':'كلمة المرور','password_hint':'أدخل كلمة المرور','enter':'دخول','wrong_password':'كلمة المرور غير صحيحة.','password_missing':'إعداد كلمة المرور غير مكتمل.','upload_error':'اختر الملف الصحيح أولاً.','replace_ok':'تم استبدال الملف بنجاح.','cancel_ok':'تم إلغاء الملف. يمكنك اختيار أداة جديدة.','upload_hint':'اختر ملفاً مناسباً للأداة المحددة.','back':'العودة لاختيار الأداة','wallmap':'صنع اختراق جدران خرائط الداتا','wallmap_desc':'ارفع ملف الخريطة بصيغة ZIP. سيعدّل الموقع أكبر ملف بداخله تلقائياً.','wallmap_upload':'رفع ملف الخريطة ZIP','wallmap_make':'صنع اختراق الجدران','wallmap_success':'تم صنع اختراق الجدران بنجاح.','wallmap_fail':'فشل الصنع. تأكد من رفع ملف خريطة ZIP صحيح.','ice':'صنع اختراق الثلج DATA','ice_desc':'ارفع ملف Unity أو ZIP وصورة PNG اختيارياً.','ice_upload':'رفع ملف Unity أو ZIP','ice_png':'صورة الثلجة PNG (اختياري)','ice_run':'ابدأ صنع اختراق الثلج','ice_success':'لقد اكتمل التعديل الآن، نزّل الملف المعدل.','ice_fail':'فشل التنفيذ. تحقق من الملف وحاول مجدداً.','ice_running':'جارٍ تنفيذ التعديل، يرجى الانتظار...','ice_download_ready':'تنزيل الملف المعدل','ice_download':'تنزيل الملف المعدل','language':'English'},
'en': {'logout':'Log out','tag':'ZYRON SCRIPT MAKER','title':'Location ESP Maker','subtitle':'Choose the location tool to get started.','shader':'Make Location ESP for SHADER','optional':'Make Location ESP for OPTIONAL','shader_desc':'Upload a Shader file, then choose the ESP color.','optional_desc':'Upload an Optional file, then choose the ESP color.','upload_shader':'Upload Shader file','upload_optional':'Upload Optional file','choose_file':'Choose file','no_file':'No file selected','color':'Choose ESP color','red':'Red','yellow':'Yellow','blue':'Blue','coldblue':'Cold blue','green':'Green','purple':'Purple','make':'Create Location ESP','download':'Download modified file','cancel':'Cancel file','replace':'Replace file','success':'Location ESP created successfully','failure':'Creation failed. Make sure you uploaded the correct file.','file':'Current file','login_sub':'Sign in to ZYRON','password':'Password','password_hint':'Enter password','enter':'Sign in','wrong_password':'Incorrect password.','password_missing':'Password is not configured.','upload_error':'Choose the correct file first.','replace_ok':'File replaced successfully.','cancel_ok':'File cancelled. You can choose another tool.','upload_hint':'Choose a file for the selected tool.','back':'Back to tool selection','wallmap':'Make Data Map Wallhack','wallmap_desc':'Upload the map as a ZIP file. The site will automatically modify the largest file inside.','wallmap_upload':'Upload map ZIP file','wallmap_make':'Create wall penetration','wallmap_success':'Wall penetration created successfully.','wallmap_fail':'Creation failed. Make sure you uploaded a valid map ZIP file.','ice':'Create DATA Ice Wallhack','ice_desc':'Upload a Unity file or ZIP, and optionally a PNG image.','ice_upload':'Upload Unity file or ZIP','ice_png':'New Ice PNG (optional)','ice_run':'Create DATA Ice Wallhack','ice_success':'Editing is complete. Download the modified file now.','ice_fail':'Execution failed. Check the file and try again.','ice_running':'Processing your file. Please wait...','ice_download_ready':'Download modified file','ice_download':'Download modified file','language':'العربية'}
}


def tr(key):
    return TEXT.get(session.get('lang','ar'),TEXT['ar']).get(key,key)

def csrf_token():
    if not session.get('csrf'): session['csrf'] = secrets.token_urlsafe(32)
    return session['csrf']

def csrf_ok():
    return bool(session.get('csrf') and secrets.compare_digest(session['csrf'], request.form.get('csrf','')))

def require_csrf():
    if not csrf_ok(): abort(400, 'انتهت صلاحية الطلب. حدّث الصفحة وحاول مجدداً.')

def login_required(fn):
    @wraps(fn)
    def wrapped(*args, **kwargs):
        if not session.get('authenticated'):
            if request.headers.get('X-Requested-With') == 'XMLHttpRequest':
                return jsonify({'ok': False, 'message': 'انتهت الجلسة. حدّث الصفحة وسجّل الدخول مجدداً.'}), 401
            return redirect(url_for('login'))
        return fn(*args, **kwargs)
    return wrapped

def workspace():
    token=session.get('workspace')
    if not token or not re.fullmatch(r'[a-f0-9]{48}',token): return None
    p=(ROOT/token).resolve()
    return p if p.parent==ROOT.resolve() and p.is_dir() else None

def current_file():
    folder=workspace(); name=session.get('filename')
    if not folder or not name: return None
    p=(folder/name).resolve()
    return p if p.parent==folder.resolve() and p.is_file() else None

def load_env():
    p=current_file()
    if not p: raise ValueError('ارفع ملف Unity أولاً.')
    return ArisuFxPy.load(str(p))

def type_name(obj):
    try: return obj.type.name
    except Exception: return 'Unknown'

def false_to_true(value):
    count=0
    if isinstance(value,dict):
        for k,v in list(value.items()):
            if v is False: value[k]=True; count+=1
            elif isinstance(v,str) and v.casefold()=='false': value[k]='true'; count+=1
            else: count+=false_to_true(v)
    elif isinstance(value,list):
        for i,v in enumerate(value):
            if v is False: value[i]=True; count+=1
            elif isinstance(v,str) and v.casefold()=='false': value[i]='true'; count+=1
            else: count+=false_to_true(v)
    return count

def save_env(env, output):
    file_obj=getattr(env,'file',None)
    save=getattr(file_obj,'save',None)
    if callable(save):
        raw=save(packer='lzma')
        if isinstance(raw,(bytes,bytearray,memoryview)):
            Path(output).write_bytes(bytes(raw)); return
    files=getattr(env,'files',None)
    if isinstance(files,dict):
        candidates=[x for x in files.values() if callable(getattr(x,'save',None))]
        if len(candidates)==1:
            raw=candidates[0].save(packer='lzma')
            if isinstance(raw,(bytes,bytearray,memoryview)):
                Path(output).write_bytes(bytes(raw)); return
    raise TypeError('تعذر حفظ الملف بصيغة Unity المدعومة.')

def record(message):
    items=session.get('history',[]); items.insert(0,message); session['history']=items[:12]

@app.after_request
def security_headers(response):
    response.headers['X-Content-Type-Options']='nosniff'
    response.headers['X-Frame-Options']='DENY'
    response.headers['Referrer-Policy']='same-origin'
    response.headers['Cache-Control']='no-store'
    return response

@app.get('/')
def home():
    if not session.get('authenticated'):
            if request.headers.get('X-Requested-With') == 'XMLHttpRequest':
                return jsonify({'ok': False, 'message': 'انتهت الجلسة. حدّث الصفحة وسجّل الدخول مجدداً.'}), 401
            return redirect(url_for('login'))
    return redirect(url_for('dashboard'))

@app.route('/login',methods=['GET','POST'])
def login():
    if request.method=='POST':
        require_csrf()
        if not SITE_PASSWORD:
            flash(tr('password_missing'),'error')
        elif secrets.compare_digest(request.form.get('password',''),SITE_PASSWORD):
            session.clear(); session['authenticated']=True; session['csrf']=secrets.token_urlsafe(32)
            session['workspace']=secrets.token_hex(24); session['history']=[]
            (ROOT/session['workspace']).mkdir(parents=True,exist_ok=True)
            return redirect(url_for('dashboard'))
        else: flash(tr('wrong_password'),'error')
    return render_template('login.html',csrf=csrf_token(),t=TEXT.get(session.get('lang','ar'),TEXT['ar']),lang=session.get('lang','ar'))

@app.post('/logout')
@login_required
def logout():
    require_csrf(); folder=workspace()
    if folder: shutil.rmtree(folder,ignore_errors=True)
    session.clear(); return redirect(url_for('login'))

@app.route('/dashboard',methods=['GET'])
@login_required
def dashboard():
    p=current_file()
    return render_template('dashboard.html',csrf=csrf_token(),filename=p.name if p else None,
                           file_size=p.stat().st_size if p else 0,history=session.get('history',[]),t=TEXT.get(session.get('lang','ar'),TEXT['ar']),lang=session.get('lang','ar'))

@app.post('/upload')
@login_required
def upload():
    require_csrf(); f=request.files.get('file')
    if not f or not f.filename: flash('اختر ملف Unity أولاً.','error'); return redirect(url_for('dashboard'))
    name=secure_filename(f.filename)
    if not name: flash('اسم الملف غير صالح.','error'); return redirect(url_for('dashboard'))
    folder=workspace(); target=folder/name
    f.save(target); session['filename']=name
    record('تم تحميل ملف العمل: '+name)
    flash('تم تحميل الملف بنجاح. اختر الأداة التي تريد استخدامها.','success')
    return redirect(url_for('dashboard'))


@app.post('/replace')
@login_required
def replace_file():
    require_csrf()
    f=request.files.get('file')
    if not f or not f.filename:
        flash('اختر ملف Shader للاستبدال.','error')
        return redirect(url_for('dashboard'))
    name=secure_filename(f.filename)
    if not name:
        flash('اسم الملف غير صالح.','error')
        return redirect(url_for('dashboard'))
    folder=workspace()
    if not folder:
        abort(400)
    old=current_file()
    target=folder/name
    if old and old != target:
        old.unlink(missing_ok=True)
    f.save(target)
    session['filename']=name
    record('تم استبدال ملف العمل: '+name)
    flash(tr('replace_ok'),'success')
    return redirect(url_for('dashboard'))

@app.post('/cancel-file')
@login_required
def cancel_file():
    require_csrf()
    folder=workspace()
    if folder:
        for child in folder.iterdir():
            if child.is_file() or child.is_symlink(): child.unlink(missing_ok=True)
            elif child.is_dir(): shutil.rmtree(child,ignore_errors=True)
    session.pop('filename',None)
    record('تم إلغاء ملف العمل')
    flash(tr('cancel_ok'),'success')
    return redirect(url_for('dashboard'))

@app.post('/tool')
@login_required
def special_tool():
    require_csrf()
    try:
        action=request.form.get('action','')
        if action not in ('location','optional'): raise ValueError()
        color=request.form.get('shader_color','').strip().lower()
        filename=COLOR_FILES.get(color)
        if not filename: raise ValueError()
        f=request.files.get('file')
        if not f or not f.filename: raise ValueError()
        name=secure_filename(f.filename)
        if not name: raise ValueError()
        folder=workspace()
        if not folder: raise ValueError()
        source=folder/name
        f.save(source)
        env=ArisuFxPy.load(str(source))
        ids=OPTIONAL_SHADER_IDS if action=='optional' else SHADER_IDS
        objects={int(o.path_id):o for o in env.objects}
        if any(pid not in objects for pid in ids): raise ValueError()
        if any(type_name(objects[pid]).casefold()!='shader' for pid in ids): raise ValueError()
        req=urllib.request.Request(TEMPLATE_BASE+filename,headers={'User-Agent':'ZYRON/1.0'})
        with urllib.request.urlopen(req,timeout=25) as response: raw=response.read(2*1024*1024+1)
        if len(raw)>2*1024*1024: raise ValueError()
        template=json.loads(raw.decode('utf-8-sig'))
        if not isinstance(template,dict): raise ValueError()
        for pid in ids: objects[pid].patch(json.loads(json.dumps(template)))
        suffix=('OPTIONAL_' if action=='optional' else '')+'LOCATION_'+color.upper()
        output=folder/f'{source.stem}_{suffix}{source.suffix}'
        save_env(env,output)  # Mandatory LZMA packing.
        source.unlink(missing_ok=True)
        session['filename']=output.name
        session['selected_tool']=action
        record('تم صنع كشف أماكن بنجاح')
        flash(tr('success'),'success')
    except Exception:
        flash(tr('failure'),'error')
    return redirect(url_for('dashboard'))

@app.post('/wallhack-map')
@login_required
def wallhack_map():
    require_csrf()
    folder=workspace()
    uploaded=request.files.get('map_zip')
    temp_asset=None
    packed_asset=None
    try:
        if not folder or not uploaded or not uploaded.filename:
            raise ValueError('missing upload')
        safe_name=secure_filename(uploaded.filename)
        if not safe_name or not safe_name.lower().endswith('.zip'):
            raise ValueError('zip required')
        input_zip=folder/'incoming_map.zip'
        uploaded.save(input_zip)
        with zipfile.ZipFile(input_zip,'r') as zin:
            infos=[i for i in zin.infolist() if not i.is_dir()]
            if not infos or len(infos)>4096:
                raise ValueError('invalid archive entries')
            if sum(i.file_size for i in infos)>1024*1024*1024:
                raise ValueError('archive too large')
            bad=zin.testzip()
            if bad:
                raise ValueError('corrupt archive')
            largest=max(infos,key=lambda i:i.file_size)
            if largest.file_size<=0:
                raise ValueError('empty largest member')
            raw=zin.read(largest)
        temp_asset=folder/'map_largest_input.bin'
        temp_asset.write_bytes(raw)
        env=ArisuFxPy.load(str(temp_asset))
        matched=changed=values=0
        for obj in env.objects:
            if type_name(obj).casefold()!='meshcollider':
                continue
            matched+=1
            data=obj.parse_as_dict()
            if not isinstance(data,dict):
                continue
            count=false_to_true(data)
            if count:
                obj.patch(data)
                changed+=1
                values+=count
        if not changed:
            raise ValueError('no collider changes')
        packed_asset=folder/'map_largest_modified.bin'
        save_env(env,packed_asset)  # Unity asset is always serialized with LZMA.
        output=folder/(Path(safe_name).stem+'_WALLHACK.zip')
        with zipfile.ZipFile(input_zip,'r') as zin, zipfile.ZipFile(output,'w') as zout:
            for info in zin.infolist():
                if info.filename==largest.filename:
                    data=packed_asset.read_bytes()
                else:
                    data=zin.read(info) if not info.is_dir() else b''
                zout.writestr(info,data)
        with zipfile.ZipFile(output,'r') as check:
            if check.testzip():
                raise ValueError('output archive verification failed')
        input_zip.unlink(missing_ok=True)
        temp_asset.unlink(missing_ok=True)
        packed_asset.unlink(missing_ok=True)
        session['filename']=output.name
        record(tr('wallmap_success'))
        flash(tr('wallmap_success'),'success')
    except Exception:
        for item in (temp_asset,packed_asset):
            if item: item.unlink(missing_ok=True)
        flash(tr('wallmap_fail'),'error')
    return redirect(url_for('dashboard'))


def _object_name(obj):
    try:
        name=obj.peek_name()
        if isinstance(name,str): return name
    except Exception: pass
    try:
        data=obj.parse_as_dict()
        if isinstance(data,dict): return data.get('m_Name','')
    except Exception: pass
    return ''

def _delete_unity_object(obj):
    """Remove the complete object from its owning SerializedFile object table."""
    path_id=int(obj.path_id)
    owner=getattr(obj,'assets_file',None)
    if owner is None: owner=getattr(obj,'assetsfile',None)
    table=getattr(owner,'objects',None) if owner is not None else None
    if isinstance(table,dict) and path_id in table:
        table.pop(path_id)
        return True
    raise RuntimeError('تعذر حذف عنصر Unity من جدول العناصر بأمان.')

def _process_ice_unity(source, output, png_bytes=None):
    source=Path(source); output=Path(output)
    app.logger.warning('[ICE] بدء معالجة Unity: %s | الحجم=%s bytes | PNG=%s', source.name, source.stat().st_size if source.exists() else -1, bool(png_bytes))
    stage='تحميل ملف Unity'
    replacement=None
    try:
        env=ArisuFxPy.load(str(source))
        stage='قراءة قائمة عناصر Unity'
        objects=list(env.objects)
        app.logger.warning('[ICE] تم تحميل الملف. عدد العناصر=%d', len(objects))
        box_count=0; changed_boxes=0; deleted=0; textures=0
        if png_bytes:
            stage='فتح صورة PNG'
            from PIL import Image
            with Image.open(io.BytesIO(png_bytes)) as opened:
                opened.verify()
            with Image.open(io.BytesIO(png_bytes)) as opened:
                replacement=opened.convert('RGBA')
            app.logger.warning('[ICE] PNG جاهزة: %dx%d | bytes=%d', replacement.width, replacement.height, len(png_bytes))

        # First update colliders and textures, then delete exact-name IceWall objects.
        for index, obj in enumerate(objects, 1):
            typ=type_name(obj).casefold()
            if typ=='boxcollider':
                box_count+=1
                stage=f'قراءة BoxCollider رقم {box_count}'
                tree=obj.parse_as_dict()
                if isinstance(tree,dict):
                    count=false_to_true(tree)
                    if count:
                        stage=f'حفظ BoxCollider رقم {box_count}'
                        obj.patch(tree); changed_boxes+=count
            elif typ=='texture2d' and replacement is not None:
                # Only replace textures whose Unity object name begins with the exact prefix IceWall.
                # All other Texture2D objects are left untouched and are never fully parsed or saved.
                name=''
                try:
                    name=obj.peek_name() or ''
                except Exception:
                    name=''
                if not isinstance(name, str) or not name.startswith('IceWall'):
                    continue
                textures+=1
                try:
                    stage=f'قراءة صورة الثلج IceWall رقم {textures} ({name})'
                    app.logger.warning('[ICE] %s', stage)
                    data=obj.parse_as_object()
                    stage=f'استبدال صورة الثلج IceWall رقم {textures} ({name})'
                    data.image=replacement.copy()
                    stage=f'حفظ صورة الثلج IceWall رقم {textures} ({name})'
                    data.save()
                    app.logger.warning('[ICE] اكتمل حفظ صورة IceWall رقم %d: %s', textures, name)
                except Exception as exc:
                    app.logger.exception('[ICE] فشل عند %s', stage)
                    raise RuntimeError(f'توقفت العملية عند {stage}: {str(exc)[:150]}') from exc

        stage='حذف عناصر IceWall المطابقة'
        for obj in objects:
            if _object_name(obj)=='IceWall':
                _delete_unity_object(obj); deleted+=1
        app.logger.warning('[ICE] إحصائيات: BoxCollider=%d, changed=%d, IceWall deleted=%d, IceWall textures replaced=%d', box_count, changed_boxes, deleted, textures)
        if box_count==0 and deleted==0 and textures==0:
            raise ValueError('لم يتم العثور على BoxCollider أو IceWall أو Texture2D قابلة للتعديل.')
        stage='حفظ ملف Unity النهائي بضغط LZMA'
        app.logger.warning('[ICE] بدء الحفظ النهائي بضغط LZMA: %s', output.name)
        save_env(env,output)
        app.logger.warning('[ICE] اكتمل الحفظ النهائي: %s | الحجم=%s bytes', output.name, output.stat().st_size if output.exists() else -1)
        return {'box':box_count,'changed':changed_boxes,'deleted':deleted,'textures':textures}
    except Exception as exc:
        app.logger.exception('[ICE] فشل في المرحلة: %s', stage)
        if isinstance(exc, (ValueError, RuntimeError)):
            raise
        raise RuntimeError(f'فشل أثناء {stage}: {str(exc)[:180]}') from exc
    finally:
        if replacement is not None:
            try: replacement.close()
            except Exception: pass

@app.post('/ice-data')
@login_required
def ice_data():
    app.logger.warning('[ICE] وصل طلب /ice-data | content_length=%s | content_type=%s | file_fields=%s', request.content_length, request.content_type, list(request.files.keys()))
    folder=workspace()
    upload=request.files.get('ice_file'); png=request.files.get('ice_png')
    temp_png=None
    try:
        if not csrf_ok():
            return jsonify({'ok': False, 'message': 'انتهت صلاحية الطلب. حدّث الصفحة وحاول مجدداً.'}), 400
        if not folder or not upload or not upload.filename: raise ValueError('missing Unity file')
        safe=secure_filename(upload.filename)
        if not safe: raise ValueError('bad filename')
        input_path=folder/('ice_input_'+safe); upload.save(input_path)
        app.logger.warning('[ICE] تم استلام ملف Unity: %s | الحجم=%s bytes', safe, input_path.stat().st_size)
        png_bytes=None
        if png and png.filename:
            if not png.filename.lower().endswith('.png'): raise ValueError('PNG required')
            png_bytes=png.read(20*1024*1024+1)
            app.logger.warning('[ICE] تم استلام PNG: %s | الحجم=%s bytes', secure_filename(png.filename), len(png_bytes))
            if len(png_bytes)>20*1024*1024: raise ValueError('PNG too large')
            from PIL import Image
            Image.open(io.BytesIO(png_bytes)).verify()
        summary=[]
        if safe.lower().endswith('.zip'):
            output=folder/(Path(safe).stem+'_ICE_DATA.zip')
            with zipfile.ZipFile(input_path,'r') as zin:
                infos=zin.infolist()
                files=[i for i in infos if not i.is_dir()]
                if not files or len(files)>4096 or sum(i.file_size for i in files)>1024*1024*1024: raise ValueError('invalid zip')
                if zin.testzip(): raise ValueError('corrupt zip')
                with zipfile.ZipFile(output,'w',zipfile.ZIP_DEFLATED) as zout:
                    for info in infos:
                        raw=zin.read(info) if not info.is_dir() else b''
                        if info.is_dir(): zout.writestr(info,b''); continue
                        ext=Path(info.filename).suffix.lower()
                        if ext in ('.assets','.bundle','.unity3d','.assetbundle',''):
                            src=folder/'ice_member_input.bin'; dst=folder/'ice_member_output.bin'
                            src.write_bytes(raw)
                            try:
                                stats=_process_ice_unity(src,dst,png_bytes)
                                raw=dst.read_bytes(); summary.append((info.filename,stats))
                            except Exception:
                                # Keep unrelated/non-Unity ZIP entries unchanged; fail only if none were processable.
                                pass
                            finally:
                                src.unlink(missing_ok=True); dst.unlink(missing_ok=True)
                        zout.writestr(info,raw)
            if not summary: raise ValueError('لم يتم العثور على ملفات Unity قابلة للمعالجة داخل ZIP.')
        else:
            output=folder/(Path(safe).stem+'_ICE_DATA'+Path(safe).suffix)
            stats=_process_ice_unity(input_path,output,png_bytes); summary.append((safe,stats))
        input_path.unlink(missing_ok=True)
        session['filename']=output.name
        total_box=sum(x[1]['box'] for x in summary); total_deleted=sum(x[1]['deleted'] for x in summary); total_tex=sum(x[1]['textures'] for x in summary)
        message=f"{tr('ice_success')} BoxCollider: {total_box} | IceWall محذوفة: {total_deleted} | الصور المستبدلة: {total_tex}"
        record(message)
        return jsonify({'ok':True,'message':message,'download_url':url_for('download'),'filename':output.name})
    except Exception as exc:
        return jsonify({'ok':False,'message':f"{tr('ice_fail')} {str(exc)[:220]}"}), 400

@app.get('/language/<lang>')
def set_language(lang):
    if lang not in ('ar','en'): abort(404)
    session['lang']=lang
    return redirect(request.referrer or url_for('home'))

@app.get('/download')
@login_required
def download():
    p=current_file()
    if not p: abort(404)
    return send_file(p,as_attachment=True,download_name=p.name)

@app.errorhandler(400)
def bad_request(error):
    if request.headers.get('X-Requested-With') == 'XMLHttpRequest':
        return jsonify({'ok': False, 'message': str(getattr(error, 'description', '') or 'الطلب غير صالح.')}), 400
    return getattr(error, 'description', 'الطلب غير صالح.'), 400

@app.errorhandler(401)
def unauthorized(_error):
    if request.headers.get('X-Requested-With') == 'XMLHttpRequest':
        return jsonify({'ok': False, 'message': 'انتهت الجلسة. حدّث الصفحة وسجّل الدخول مجدداً.'}), 401
    return redirect(url_for('login'))

@app.errorhandler(413)
def too_large(_error):
    message='حجم الملف يتجاوز الحد المسموح (100 MB).'
    if request.headers.get('X-Requested-With') == 'XMLHttpRequest':
        return jsonify({'ok': False, 'message': message}), 413
    return message, 413

@app.errorhandler(500)
def server_error(_error):
    app.logger.exception('Unhandled server error')
    if request.headers.get('X-Requested-With') == 'XMLHttpRequest':
        return jsonify({'ok': False, 'message': 'حدث خطأ داخل الخادم أثناء المعالجة. راجع سجل Render لمعرفة التفاصيل.'}), 500
    return 'حدث خطأ داخل الخادم. حاول مجدداً.', 500

if __name__=='__main__': app.run(host='0.0.0.0',port=int(os.environ.get('PORT','5000')))
