import os, re, json, secrets, shutil, urllib.request, zipfile, tempfile
from pathlib import Path
from functools import wraps
import ArisuFxPy
from flask import Flask, request, redirect, url_for, session, flash, render_template, send_file, abort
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
'ar': {'logout':'خروج','tag':'ZYRON SCRIPT MAKER','title':'صنع كشف الأماكن','subtitle':'اختر نوع كشف الأماكن للبدء.','shader':'صنع كشف أماكن لـ SHADER','optional':'صنع كشف أماكن لـ OPTIONAL','shader_desc':'ارفع ملف Shader ثم اختر لون الكشف.','optional_desc':'ارفع ملف Optional ثم اختر لون الكشف.','upload_shader':'رفع ملف Shader','upload_optional':'رفع ملف Optional','choose_file':'اختيار الملف','no_file':'لم يتم اختيار ملف','color':'اختر لون الكشف','red':'أحمر','yellow':'أصفر','blue':'أزرق','coldblue':'أزرق بارد','green':'أخضر','purple':'بنفسجي','make':'ابدأ صنع كشف الأماكن','download':'تنزيل الملف المعدل','cancel':'إلغاء الملف','replace':'استبدال الملف','success':'تم صنع كشف أماكن بنجاح','failure':'فشل الصنع، تأكد من رفع الملف الصحيح.','file':'الملف الحالي','login_sub':'تسجيل الدخول إلى ZYRON','password':'كلمة المرور','password_hint':'أدخل كلمة المرور','enter':'دخول','wrong_password':'كلمة المرور غير صحيحة.','password_missing':'إعداد كلمة المرور غير مكتمل.','upload_error':'اختر الملف الصحيح أولاً.','replace_ok':'تم استبدال الملف بنجاح.','cancel_ok':'تم إلغاء الملف. يمكنك اختيار أداة جديدة.','upload_hint':'اختر ملفاً مناسباً للأداة المحددة.','back':'العودة لاختيار الأداة','wallmap':'صنع اختراق جدران خرائط الداتا','wallmap_desc':'ارفع ملف الخريطة بصيغة ZIP. سيعدّل الموقع أكبر ملف بداخله تلقائياً.','wallmap_upload':'رفع ملف الخريطة ZIP','wallmap_make':'صنع اختراق الجدران','wallmap_success':'تم صنع اختراق الجدران بنجاح.','wallmap_fail':'فشل الصنع. تأكد من رفع ملف خريطة ZIP صحيح.','language':'English'},
'en': {'logout':'Log out','tag':'ZYRON SCRIPT MAKER','title':'Location ESP Maker','subtitle':'Choose the location tool to get started.','shader':'Make Location ESP for SHADER','optional':'Make Location ESP for OPTIONAL','shader_desc':'Upload a Shader file, then choose the ESP color.','optional_desc':'Upload an Optional file, then choose the ESP color.','upload_shader':'Upload Shader file','upload_optional':'Upload Optional file','choose_file':'Choose file','no_file':'No file selected','color':'Choose ESP color','red':'Red','yellow':'Yellow','blue':'Blue','coldblue':'Cold blue','green':'Green','purple':'Purple','make':'Create Location ESP','download':'Download modified file','cancel':'Cancel file','replace':'Replace file','success':'Location ESP created successfully','failure':'Creation failed. Make sure you uploaded the correct file.','file':'Current file','login_sub':'Sign in to ZYRON','password':'Password','password_hint':'Enter password','enter':'Sign in','wrong_password':'Incorrect password.','password_missing':'Password is not configured.','upload_error':'Choose the correct file first.','replace_ok':'File replaced successfully.','cancel_ok':'File cancelled. You can choose another tool.','upload_hint':'Choose a file for the selected tool.','back':'Back to tool selection','wallmap':'Make Data Map Wallhack','wallmap_desc':'Upload the map as a ZIP file. The site will automatically modify the largest file inside.','wallmap_upload':'Upload map ZIP file','wallmap_make':'Create wall penetration','wallmap_success':'Wall penetration created successfully.','wallmap_fail':'Creation failed. Make sure you uploaded a valid map ZIP file.','language':'العربية'}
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
        if not session.get('authenticated'): return redirect(url_for('login'))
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
    if not session.get('authenticated'): return redirect(url_for('login'))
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

@app.errorhandler(413)
def too_large(_): return 'حجم الملف يتجاوز الحد المسموح (100 MB).',413

if __name__=='__main__': app.run(host='0.0.0.0',port=int(os.environ.get('PORT','5000')))
