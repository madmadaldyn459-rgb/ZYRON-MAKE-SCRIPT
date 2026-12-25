(() => {
 const c=document.getElementById('particles');
 if(!c) return;
 const ctx=c.getContext('2d',{alpha:true});
 if(!ctx) return;
 const reduce=window.matchMedia('(prefers-reduced-motion: reduce)').matches;
 const mobile=window.matchMedia('(max-width: 760px)').matches;
 if(reduce){c.hidden=true;return;}
 let w=0,h=0,dpr=1,dots=[],raf=0,last=0;
 const count=mobile?12:28;
 function resize(){
  dpr=Math.min(window.devicePixelRatio||1,1.25);
  w=Math.floor(window.innerWidth*dpr);h=Math.floor(window.innerHeight*dpr);
  c.width=w;c.height=h;c.style.width='100%';c.style.height='100%';
  dots=Array.from({length:count},()=>({x:Math.random()*w,y:Math.random()*h,vx:(Math.random()-.5)*.13*dpr,vy:(Math.random()-.5)*.13*dpr,r:(Math.random()*1.1+.35)*dpr}));
 }
 function draw(now){
  raf=0;if(document.hidden)return;
  if(now-last<40){raf=requestAnimationFrame(draw);return;}last=now;
  ctx.clearRect(0,0,w,h);
  for(let i=0;i<dots.length;i++){
   const a=dots[i];a.x+=a.vx;a.y+=a.vy;
   if(a.x<0||a.x>w)a.vx*=-1;if(a.y<0||a.y>h)a.vy*=-1;
   ctx.beginPath();ctx.arc(a.x,a.y,a.r,0,Math.PI*2);ctx.fillStyle='rgba(143,202,255,.48)';ctx.fill();
   if(!mobile){for(let j=i+1;j<dots.length;j++){const b=dots[j],dx=a.x-b.x,dy=a.y-b.y,dist=dx*dx+dy*dy;if(dist<10000*dpr*dpr){ctx.strokeStyle='rgba(94,155,255,.09)';ctx.lineWidth=1;ctx.beginPath();ctx.moveTo(a.x,a.y);ctx.lineTo(b.x,b.y);ctx.stroke();}}}
  }
  raf=requestAnimationFrame(draw);
 }
 function start(){if(!raf&&!document.hidden)raf=requestAnimationFrame(draw);}
 function stop(){if(raf){cancelAnimationFrame(raf);raf=0;}}
 resize();start();
 window.addEventListener('resize',()=>{resize();last=0;start()},{passive:true});
 document.addEventListener('visibilitychange',()=>{if(document.hidden)stop();else start()});
})();
function togglePassword(){const p=document.getElementById('password');const b=document.getElementById('togglePass');if(!p)return;p.type=p.type==='password'?'text':'password';const lang=localStorage.getItem('chiko_uabe_language')||'ar';const words={ar:['إظهار','إخفاء'],en:['Show','Hide']};b.textContent=(words[lang]||words.ar)[p.type==='password'?0:1];}
document.addEventListener('submit',e=>{const b=e.target.querySelector('button[type=submit],button:not([type])');if(b&&!b.dataset.noLoading){b.dataset.original=b.innerHTML;b.innerHTML=(localStorage.getItem('chiko_uabe_language')||'ar')==='en'?'Processing…':'جارٍ التنفيذ…';b.disabled=true;}});
(() => {
 const colors=[['أحمر','FF0000'],['أخضر','00FF00'],['أزرق','0000FF'],['أصفر','FFFF00'],['سماوي','00FFFF'],['أرجواني','FF00FF'],['أبيض','FFFFFF'],['أسود','000000'],['برتقالي','FFA500'],['وردي','FFC0CB'],['بنفسجي','800080'],['بني','A52A2A'],['رمادي','808080'],['فضي','C0C0C0'],['ذهبي','FFD700'],['ليموني','BFFF00'],['أخضر داكن','006400'],['أخضر فاتح','90EE90'],['أزرق داكن','00008B'],['أزرق فاتح','ADD8E6'],['كحلي','000080'],['تركوازي','40E0D0'],['نيلي','4B0082'],['لافندر','E6E6FA'],['مرجاني','FF7F50'],['سلموني','FA8072'],['قرمزي','DC143C'],['عنابي','800000'],['بيج','F5F5DC'],['عاجي','FFFFF0'],['كاكي','F0E68C'],['زيتوني','808000'],['نعناعي','98FF98'],['زمردي','50C878'],['فيروزي','30D5C8'],['أزرق سماوي','87CEEB'],['ليلكي','C8A2C8'],['موف','E0B0FF'],['فوشيا','FF00FF'],['خوخي','FFE5B4'],['كرزي','DE3163'],['شوكولاتي','7B3F00'],['قمحي','F5DEB3'],['ثلجي','F0FFFF'],['أزرق ملكي','4169E1'],['أخضر بحري','2E8B57'],['أحمر طوبي','B22222'],['أصفر ليموني','FFFACD']];
 const palette=document.getElementById('rgbPalette');
 if(palette){const frag=document.createDocumentFragment();colors.forEach(([name,hex])=>{const b=document.createElement('button');b.type='button';b.className='swatch';b.title=`${name} #${hex}`;b.style.background='#'+hex;b.setAttribute('aria-label',name);b.addEventListener('click',()=>{const r=parseInt(hex.slice(0,2),16),g=parseInt(hex.slice(2,4),16),bl=parseInt(hex.slice(4,6),16);document.getElementById('rgbHex').value='#'+hex;document.getElementById('rgbRgb').value=`${r}, ${g}, ${bl}`;document.getElementById('rgbRgba').value=`${r}, ${g}, ${bl}, 1`;});frag.appendChild(b);});palette.appendChild(frag);}
})();

// Keep tool navigation simple: only one section expanded at a time.
document.addEventListener('DOMContentLoaded',()=>{
 const groups=[...document.querySelectorAll('.tool-group')];
 groups.forEach(group=>group.addEventListener('toggle',()=>{
  if(group.open) groups.forEach(other=>{if(other!==group) other.open=false;});
 }));
});

// PathID quick actions and multi-selection replacement.
document.addEventListener('DOMContentLoaded',()=>{
 const dialog=document.getElementById('pathActionDialog');
 const close=document.getElementById('closePathDialog');
 const view=document.getElementById('viewPathObject');
 const meta=document.getElementById('pathDialogMeta');
 const extractId=document.getElementById('extractPathId');
 const replaceId=document.getElementById('replacePathId');
 function openPath(btn){const pid=btn.dataset.pid; if(!dialog||!pid)return; extractId.value=pid;replaceId.value=pid;view.href='/object/'+encodeURIComponent(pid);meta.textContent='PathID: '+pid+' · '+(btn.dataset.type||'')+' · '+(btn.dataset.name||'');if(dialog.showModal)dialog.showModal();else alert('PathID: '+pid);}
 document.querySelectorAll('.pid-action,.open-path-actions').forEach(b=>b.addEventListener('click',()=>openPath(b)));
 close?.addEventListener('click',()=>dialog.close());
 dialog?.addEventListener('click',e=>{if(e.target===dialog)dialog.close();});
 const checks=[...document.querySelectorAll('.path-check')],all=document.getElementById('selectAllPathIds');
 const hidden=document.getElementById('selectedPathIds'),exportHidden=document.getElementById('selectedExportPathIds'),count=document.getElementById('selectedPathCount');
 function update(){const ids=checks.filter(c=>c.checked).map(c=>c.value);if(hidden)hidden.value=ids.join(',');if(exportHidden)exportHidden.value=ids.join(',');if(count)count.textContent=ids.length?((localStorage.getItem('chiko_uabe_language')||'ar')==='en'?`Selected ${ids.length} item(s)`:`تم تحديد ${ids.length} عنصر`):((localStorage.getItem('chiko_uabe_language')||'ar')==='en'?'No items selected':'لم تحدد أي عنصر');if(all){all.checked=checks.length>0&&ids.length===checks.length;all.indeterminate=ids.length>0&&ids.length<checks.length;}}
 all?.addEventListener('change',()=>{checks.forEach(c=>c.checked=all.checked);update();});checks.forEach(c=>c.addEventListener('change',update));
 ['selectedReplaceForm','selectedExportForm'].forEach(id=>document.getElementById(id)?.addEventListener('submit',e=>{update();const field=e.target.querySelector('input[name=path_ids]');if(!field?.value){e.preventDefault();alert('حدد PathID واحدة على الأقل أولاً.');}}));update();
});

// CHIKO UABE multilingual interface. Language is shared by login and workspace.
(() => {
 const dictionaries = {
  en: {
   'مرحباً بعودتك':'Welcome back','بحث':'Search','تراجع':'Undo','نسخ':'Copy','لصق':'Paste','حفظ':'Save','جاهز':'Ready','السابق':'Previous','التالي':'Next','انتقال':'Go','لم يتم تحديد بايت':'No byte selected','جارٍ تحميل بيانات الملف…':'Loading file data…','جارٍ تحميل البيانات…':'Loading data…','لم يتم تحديد بايت':'No byte selected','بحث متقدم':'Advanced search','نوع البحث':'Search type','القيمة':'Value','حجم القيمة':'Value size','ترتيب البايتات':'Byte order','Little endian':'Little endian','Big endian':'Big endian','جارٍ البحث في الملف…':'Searching file…','لم يتم العثور على نتائج.':'No matches found.','تم نسخ البيانات':'Bytes copied','تعذر النسخ':'Copy unavailable','تعذر اللصق: انسخ بايتات HEX أولاً':'Paste failed: copy HEX bytes first','توجد تعديلات غير محفوظة':'Unsaved changes','لا توجد تعديلات لحفظها':'No changes to save','جارٍ حفظ التعديلات…':'Saving changes…','تم الحفظ في نسخة جديدة':'Saved as a new copy','تم نسخ البيانات':'Bytes copied','لم يتم تحديد بايت':'No byte selected','إغلاق':'Close','العودة':'Back','اختر نوع البحث':'Choose search type','تم العثور على نتائج':'Matches found','HEX Editor':'HEX Editor','مساحة عمل متقدمة لإدارة ملفات Unity وتعديلها بأمان.':'An advanced workspace to manage and edit Unity files.','كلمة المرور':'Password','أدخل كلمة المرور للمتابعة':'Enter your password to continue','إظهار':'Show','إخفاء':'Hide','دخول إلى مساحة العمل':'Enter workspace','دخول':'Sign in','مركز أدوات Unity — اختر القسم ثم الأداة التي تريدها':'Unity tools center — choose a section, then a tool','تسجيل الخروج':'Log out','حالة المحرك':'Engine status','● جاهز':'● Ready','عدد الكائنات':'Object count','الملف المفتوح':'Open file','لم ترفع ملفاً بعد':'No file uploaded yet','البداية':'Getting started','١. رفع ملف Unity':'1. Upload a Unity file','اختر ملفك من الهاتف أو الكمبيوتر. لا يشترط اسم امتداد محدد؛ سيحاول المحرك قراءة محتواه.':'Choose a file from your phone or computer. No specific extension is required; the engine will try to read its contents.','اختر الملف':'Choose file','رفع الملف وقراءته':'Upload and read file','ماذا بعد الرفع؟':'What happens after upload?','إذا نجحت القراءة ستظهر قائمة الكائنات وعددها، وبعدها افتح أي قسم أدناه لتنفيذ عملية.':'If reading succeeds, the object list and count will appear. Then open any section below to perform an operation.','استعراض الملف':'Explore file','٢. مستكشف الكائنات':'2. Object explorer','ابحث عن العنصر بواسطة PathID أو Type أو الاسم، ثم اضغط «فتح / تعديل».':'Find an object by PathID, type, or name, then choose “Open / Edit”.','كلمة البحث':'Search','ترتيب النتائج':'Sort results','الترتيب الأصلي':'Original order','PathID تصاعدي':'PathID ascending','PathID تنازلي':'PathID descending','حسب النوع':'By type','حسب الاسم':'By name','بحث وترتيب':'Search and sort','مسح البحث':'Clear search','طريقة الاستخدام:':'How to use:','اضغط على أي PathID لعرض خياراته، أو حدّد عدة عناصر بالمربعات ثم نفّذ استبدالاً جماعياً.':'Tap any PathID to see its actions, or select multiple objects using the checkboxes for a batch operation.','النوع':'Type','الاسم':'Name','الخيارات':'Actions','لا توجد نتائج مطابقة.':'No matching results.','إجراءات العناصر المحددة':'Selected object actions','لم تحدد أي عنصر':'No objects selected','صيغة استخراج العناصر المحددة':'Selected objects export format','استخراج المحدد وتنزيل ZIP':'Export selected and download ZIP','يتم استخراج كل PathID اخترتها في ملف ZIP، بالصيغة التي تحددها.':'Each selected PathID will be exported into a ZIP using the chosen format.','صيغة الاستبدال':'Replacement format','ملف الاستبدال':'Replacement file','استبدال المحدد':'Replace selected','سيُطبّق الملف نفسه على جميع العناصر التي اخترتها.':'The same file will be applied to all selected objects.','خيارات العنصر':'Object actions','عرض / تحرير':'View / Edit','صيغة الاستخراج':'Export format','استخراج وتنزيل':'Export and download','استبدال هذا العنصر':'Replace this object','الأدوات':'Tools','٣. اختر ما تريد فعله':'3. Choose an operation','كل زر يفتح الأدوات التابعة له. اضغط على اسم القسم لعرض الخيارات.':'Each button opens its related tools. Select a section to view its options.','الاستخراج':'Export','استخراج أي عنصر أو مجموعة بصيغة TXT أو JSON':'Export any object or group as TXT or JSON','استخراج عنصر واحد':'Export one object','أدخل PathID ثم اختر TXT أو JSON. متاح لجميع الأنواع؛ TXT للأنواع غير النصية يحفظ بنية JSON داخل ملف نصي.':'Enter a PathID and choose TXT or JSON. Available for all types; TXT stores JSON structure as plain text for non-text objects.','صيغة البيانات':'Data format','استخراج وتنزيل العنصر':'Export and download object','استخراج مجموعة عناصر':'Export multiple objects','طريقة تحديد العناصر':'Object selection method','PathID محددة':'Selected PathIDs','جميع العناصر':'All objects','PathID / Type / Name':'PathID / Type / Name','استخراج وتنزيل ZIP':'Export and download ZIP','الاستبدال والتعديل':'Replace and edit','استبدال عنصر، استبدال جماعي، أو ملفات متعددة حسب PathID':'Replace one object, batch replace, or multiple files by PathID','استبدال عنصر واحد':'Replace one object','ملف التعديل':'Edit file','استبدال العنصر':'Replace object','استبدال جماعي':'Batch replacement','يُطبّق ملف تعديل واحد على مجموعة العناصر التي تختارها.':'Apply one edit file to the group of objects you select.','العناصر المستهدفة':'Target objects','تنفيذ الاستبدال الجماعي':'Run batch replacement','استبدال متعدد — ملف مستقل لكل PathID':'Multiple replacement — one file per PathID','كل PathID الموجودة داخل ZIP':'All PathIDs found in ZIP','ملف ZIP':'ZIP file','صيغة الملفات داخل ZIP (TXT أو JSON)':'File format inside ZIP (TXT or JSON)','تنفيذ الاستبدال المتعدد':'Run multiple replacement','الأدوات الخاصة':'Special tools','أدوات MeshCollider وAvatar واستبدال النصوص داخل ZIP':'MeshCollider, Avatar, and text replacement tools inside ZIP','صنع اختراق جدران':'Wall Hack Creator','إنشاء التعديل الخاص بالجدران كما في بوت CHIKO UABE.':'Create the wall modification, as in the CHIKO UABE bot.','صنع هيدشوت في البطن':'Belly Headshot Creator','إنشاء تعديل Avatar المخصص كما في بوت CHIKO UABE.':'Create the custom Avatar modification, as in the CHIKO UABE bot.','استبدال النص داخل ZIP':'Replace text inside ZIP','ابحث عن نص داخل ملفات TXT الموجودة في ZIP واستبدله.':'Find and replace text in TXT files inside a ZIP.','النص القديم':'Old text','النص الجديد':'New text','استبدال النص وتنزيل ZIP':'Replace text and download ZIP','الحفظ والتنزيل':'Save and download','اختيار ضغط الملف ثم تنزيل النسخة المعدلة ومتابعة العمل عليها':'Choose compression, download the modified copy, and continue working on it','طريقة ضغط ملف Unity':'Unity file compression','اختر طريقة الحفظ التي تريد استخدامها عند إنشاء الملف النهائي.':'Choose the save method for the final file.','اعتماد طريقة الحفظ':'Apply save method','ضغط وحفظ نسخة جديدة':'Compress and save a new copy','بعد اختيار Original أو LZMA أو LZ4 أو LZ4HC أو None، اضغط هنا لتطبيق طريقة الضغط على الملف الحالي وإنشاء نسخة جديدة.':'After choosing Original, LZMA, LZ4, LZ4HC, or None, apply compression to create a new copy.','ضغط وحفظ بالطريقة المختارة':'Compress and save using selected method','تنزيل الملف الحالي':'Download current file','بعد الحفظ أو الضغط، استخدم هذا الزر لتنزيل آخر نسخة.':'After saving or compressing, use this button to download the latest copy.','تنزيل ملف Unity المعدّل':'Download modified Unity file','لوحة الألوان RGB':'RGB color palette','اختيار لون وعرض قيم HEX وRGB وRGBA ونسخها':'Choose a color, view HEX/RGB/RGBA values, and copy them','نسخ HEX':'Copy HEX','سجل العمليات والعناصر المستخرجة':'Activity and exported objects','مراجعة ما تم تنفيذه في جلسة العمل':'Review actions performed in this session','لا توجد عمليات بعد.':'No operations yet.','عمليات الاستخراج':'Export operations','قائمة العناصر المستخرجة':'Exported objects','تحقق من البيانات قبل الحفظ، واحتفظ دائماً بالملف الأصلي.':'Check your data before saving, and always keep the original file.','العودة إلى لوحة التحكم':'Back to dashboard','تحرير الكائن':'Edit object','بيانات الكائن':'Object data','صيغة التحرير':'Editing format','حفظ التعديلات':'Save changes','نسخ المحتوى':'Copy content','إلغاء':'Cancel','تحرير النص الخام لملف TextAsset.':'Edit raw text for this TextAsset.','تحرير بنية الكائن كنص منسق.':'Edit the object structure as formatted text.','تأكيد حفظ التعديلات في نسخة جديدة؟':'Save changes to a new copy?','إغلاق':'Close','السابق':'Previous','التالي':'Next',
   "PathID تصاعدي":"PathID ascending",
   "PathID تنازلي":"PathID descending",
   "PathID محددة":"Selected PathIDs",
   "أدخل PathID ثم اختر TXT أو JSON. متاح لجميع الأنواع؛ TXT للأنواع غير النصية يحفظ بنية JSON داخل ملف نصي.":"Enter a PathID, then choose TXT or JSON. Available for all types; TXT stores JSON structure as text for non-text types.",
   "أدخل PathID وارفع ملف TXT أو JSON. للأنواع غير TextAsset يجب أن يحتوي TXT على بنية JSON.":"Enter a PathID and upload a TXT or JSON file. For non-TextAsset types, TXT must contain JSON structure.",
   "كل زر يفتح الأدوات التابعة له. اضغط على اسم القسم لعرض الخيارات.":"Each button opens its tools. Tap a section name to show its options.",
   "اختر طريقة الحفظ التي تريد استخدامها عند إنشاء الملف النهائي.":"Choose the save method to use when creating the final file.",
   "بعد اختيار Original أو LZMA أو LZ4 أو LZ4HC أو None، اضغط هنا لتطبيق طريقة الضغط على الملف الحالي وإنشاء نسخة جديدة.":"After choosing Original, LZMA, LZ4, LZ4HC, or None, apply the compression method to create a new copy.",
   "بعد الحفظ أو الضغط، استخدم هذا الزر لتنزيل آخر نسخة.":"After saving or compressing, use this button to download the latest copy.",
   "سيُطبّق الملف نفسه على جميع العناصر التي اخترتها.":"The same file will be applied to all selected objects.",
   "يُطبّق ملف تعديل واحد على مجموعة العناصر التي تختارها.":"One modification file will be applied to the selected group of objects.",
   "اختر العناصر بواسطة PathID أو Type أو Name، أو اختر الكل. حدد TXT أو JSON؛ الصيغتان متاحتان لجميع الأنواع. ستحصل على ZIP.":"Select objects by PathID, Type, or Name, or select all. Choose TXT or JSON; both formats are available for all types. You will receive a ZIP.",
   "ارفع ZIP يحتوي ملفاً لكل عنصر. اسم كل ملف يجب أن يتضمن PathID، مثل 123456.json أو CHIKO_123456.txt.":"Upload a ZIP containing one file per object. Each filename must include its PathID, such as 123456.json or CHIKO_123456.txt.",
   "ابحث عن نص داخل ملفات TXT الموجودة في ZIP واستبدله.":"Find text in TXT files inside a ZIP and replace it.",
   "أدوات MeshCollider وAvatar واستبدال النصوص داخل ZIP":"MeshCollider, Avatar, and text replacement tools inside ZIP",
   "مراجعة ما تم تنفيذه في جلسة العمل":"Review actions performed in this session",
   "الصفحة {{page}} من {{pages}}":"Page {{page}} of {{pages}}",
   "تأكيد حفظ التعديلات في نسخة جديدة؟":"Confirm saving changes to a new copy?",
   "هل تريد تطبيق نفس ملف التعديل على العناصر المحددة؟":"Apply the same modification file to the selected objects?",
   "سيتم تطبيق نفس الملف على كل PathID المحددة. هل تريد المتابعة؟":"The same file will be applied to all selected PathIDs. Continue?",
   "هل تريد صنع اختراق جدران؟":"Create the wall hack?",
   "هل تريد صنع هيدشوت في البطن؟":"Create the belly headshot?",
   "حدد PathID واحدة على الأقل أولاً.":"Select at least one PathID first.",
   "جارٍ التنفيذ…":"Processing…",
   "PathID المراد استبداله":"PathID to replace",
   "مثال: 123456789":"Example: 123456789",
   "اكتب PathID أو Type أو Name":"Enter PathID, Type, or Name",
   "اكتب اسم Type أو Name":"Enter a Type or Name",
   "ضع كل PathID في سطر":"Put each PathID on a separate line",
   "تحديد كل عناصر الصفحة":"Select all items on this page",
   "تحرير النص الخام لملف TextAsset.":"Edit the raw text of the TextAsset file.",
   "تحرير بنية الكائن كنص منسق.":"Edit the object structure as formatted text.",
   "اختر TXT أو JSON قبل التعديل. في TextAsset يعرض TXT النص الخام، أما الأنواع الأخرى فيكون TXT ملفاً نصياً يحتوي بنية JSON نفسها. لا يتغير محتوى الكائن بسبب اختيار الامتداد وحده.":"Choose TXT or JSON before editing. For TextAsset, TXT shows raw text; for other types, TXT contains the same JSON structure as plain text. Choosing an extension alone does not change the object content.",
   "تحقق من البيانات قبل الحفظ، واحتفظ دائماً بالملف الأصلي.":"Check the data before saving, and always keep the original file."
  },
   "CHIKO UABE | دخول":"CHIKO UABE | Sign in","🌐 اللغة / Language":"🌐 Language","ابدأ باختيار ملف Unity":"Start by choosing a Unity file","اختر الملف الذي تريد تعديله. ستظهر أدوات العمل بعد تحميله بنجاح.":"Choose the file you want to edit. Workspace tools will appear after it uploads successfully.","اسحب ملف Unity وأفلته هنا":"Drag and drop your Unity file here","أو اختره من جهازك — يدعم الهاتف والكمبيوتر":"Or browse your device — mobile and desktop supported","استعراض الملفات":"Browse files","لم يتم اختيار ملف بعد":"No file selected yet","اختر ملفًا للمتابعة":"Choose a file to continue","تتم معالجة الملف داخل مساحة العمل الخاصة بجلسـتك":"Your file is processed inside your private workspace session","مستكشف الكائنات":"Object explorer","بحث":"Search","مسح":"Clear","فتح":"Open","خيارات":"Options","لا توجد نتائج.":"No results found.","استخراج المحدد ZIP":"Export selected ZIP","أدوات تعديل الملف":"File editing tools","اختر مجموعة العمل المناسبة. كل مجموعة تحتوي الأدوات المرتبطة بها فقط.":"Choose the relevant work group. Each group contains only its related tools.","اختر العناصر بواسطة PathID أو Type أو Name، أو اختر الكل. حدد TXT أو JSON؛ الصيغتان متاحتان لجميع الأنواع. ستحصل على ZIP.":"Select objects by PathID, Type, or Name, or choose all. Select TXT or JSON; both formats are available for all types. A ZIP will be created.","حسب Type":"By Type","حسب Name":"By Name","أدخل PathID وارفع ملف TXT أو JSON. للأنواع غير TextAsset يجب أن يحتوي TXT على بنية JSON.":"Enter a PathID and upload a TXT or JSON file. For non-TextAsset types, the TXT file must contain JSON structure.","ارفع ZIP يحتوي ملفاً لكل عنصر. اسم كل ملف يجب أن يتضمن PathID، مثل 123456.json أو CHIKO_123456.txt.":"Upload a ZIP containing one file per object. Each filename must include its PathID, such as 123456.json or CHIKO_123456.txt.","حفظ الملف المعدّل":"Save modified file","اختر طريقة الضغط ثم اضغط حفظ لتنفيذ الضغط وإنشاء النسخة وتنزيلها":"Choose a compression method, then save to compress, create, and download the modified copy.","ضغط وحفظ النسخة النهائية":"Compress and save final copy","طريقة الضغط":"Compression method","ضغط وحفظ وتنزيل الملف":"Compress, save, and download file","سيُنشئ الموقع نسخة جديدة بالطريقة المختارة، ويحافظ على الملف الأصلي داخل مساحة العمل حتى نجاح الحفظ.":"The site creates a new copy using the selected method and keeps the original in your workspace until saving succeeds.","CHIKO UABE · ArisuFxPy 1.25.7 · احتفظ دائماً بنسخة من الملف الأصلي.":"CHIKO UABE · ArisuFxPy 1.25.7 · Always keep a backup of the original file.","اختر TXT أو JSON قبل التعديل. في TextAsset يعرض TXT النص الخام، أما الأنواع الأخرى فيكون TXT ملفاً نصياً يحتوي بنية JSON نفسها. لا يتغير محتوى الكائن بسبب اختيار الامتداد وحده.":"Choose TXT or JSON before editing. For TextAsset, TXT displays raw text; for other types, TXT contains the same JSON structure as a text file. Choosing an extension alone does not change the object content.","تحرير النص الخام لملف TextAsset.":"Edit raw text for this TextAsset.","تحرير بنية الكائن كنص منسق.":"Edit the object structure as formatted text.","تغيير الملف":"Change file","إلغاء الملف":"Clear file","إظهار قائمة PathID":"Show PathID list","إخفاء قائمة PathID":"Hide PathID list","● جاهز للعمل":"● Ready to work","ابدأ مساحة عملك":"Start your workspace","اختر ملف Unity من جهازك":"Choose a Unity file from your device","تحميل الملف وبدء العمل":"Upload file and start","تم إغلاق الملف. يمكنك اختيار ملف جديد.":"File closed. You can choose a new file.","مساحة عمل ملفات Unity":"Unity file workspace","مساحة عمل ملفات Unity":"Unity file workspace","تحديد {{obj.path_id}}":"Select {{obj.path_id}}","تحديد الكل":"Select all","PathID عند اختيار المحددة":"PathIDs when selected","Type أو Name":"Type or Name","ابحث بـ PathID أو Type أو Name":"Search by PathID, Type, or Name","اكتب Type أو Name":"Enter Type or Name"
 };
 const languages={ar:{dir:'rtl',name:'العربية'},en:{dir:'ltr',name:'English'}};
 const storageKey='chiko_uabe_language';
 function translateTextNode(node,dict){
  if(!node||node.nodeType!==Node.TEXT_NODE||node.parentElement?.closest('script,style,textarea,code,pre'))return;
  if(node.__chikoOriginal===undefined)node.__chikoOriginal=node.nodeValue;
  const raw=node.__chikoOriginal;
  const key=raw.trim();
  if(dict[key]){node.nodeValue=raw.replace(key,dict[key]);return;}
  // Translate dynamic counters and activity summaries without changing their values.
  let translated=key.replace(/^(\d+)\s+كائن$/,'$1 objects')
                   .replace(/^(\d+)\s+عنصر$/,'$1 items')
                   .replace(/^(\d+)\s+عناصر$/,'$1 items');
  translated=translated.replace(/^(.+) — (\d+) عنصر — (.+) — (.+)$/,'$1 — $2 items — $3 — $4');
  node.nodeValue=translated!==key?raw.replace(key,translated):raw;
 }
 function translateElementAttributes(root,dict){
  const selector='[placeholder],[aria-label],[title]';
  const elements=[];
  if(root.nodeType===Node.ELEMENT_NODE&&root.matches?.(selector))elements.push(root);
  root.querySelectorAll?.(selector).forEach(el=>elements.push(el));
  elements.forEach(el=>['placeholder','aria-label','title'].forEach(attr=>{
   const store='data-chiko-original-'+attr;
   if(!el.hasAttribute(store)&&el.hasAttribute(attr))el.setAttribute(store,el.getAttribute(attr));
   const original=el.getAttribute(store);
   if(original!==null){
    let translated=dict[original]||original;
    if(attr==='aria-label'&&/^تحديد\s+/.test(original))translated=original.replace(/^تحديد\s+/,'Select ');
    el.setAttribute(attr,translated);
   }
  }));
 }
 function applyLanguage(lang){
  if(!languages[lang])lang='ar';
  const dict=dictionaries[lang]||{};
  document.documentElement.lang=lang;document.documentElement.dir=languages[lang].dir;
  document.querySelectorAll('#languageSelect').forEach(s=>s.value=lang);
  const walker=document.createTreeWalker(document.body,NodeFilter.SHOW_TEXT);
  while(walker.nextNode())translateTextNode(walker.currentNode,dict);
  translateElementAttributes(document.body,dict);
  const titles={'ar':'CHIKO UABE | مساحة العمل','en':'CHIKO UABE | Workspace'};
  const isLogin=!!document.getElementById('password');
  const isObject=!!document.getElementById('edit-data');
  if(isLogin)document.title=lang==='en'?'CHIKO UABE | Secure Access':'CHIKO UABE | تسجيل الدخول';
  else if(isObject)document.title=lang==='en'?'CHIKO UABE | Object Editor':'CHIKO UABE | محرر الكائنات';
  else if(document.getElementById('initialUnityFile')||document.querySelector('.file-overview'))document.title=titles[lang];
  localStorage.setItem(storageKey,lang);
 }
 // Translate text and labels added later by interactive components as well.
 const languageObserver=new MutationObserver(records=>{
  const lang=localStorage.getItem(storageKey)||'ar';
  const dict=dictionaries[lang]||{};
  records.forEach(record=>record.addedNodes.forEach(node=>{
   if(node.nodeType===Node.TEXT_NODE)translateTextNode(node,dict);
   else if(node.nodeType===Node.ELEMENT_NODE){
    const walker=document.createTreeWalker(node,NodeFilter.SHOW_TEXT);
    while(walker.nextNode())translateTextNode(walker.currentNode,dict);
    translateElementAttributes(node,dict);
   }
  }));
 });
 if(document.body)languageObserver.observe(document.body,{childList:true,subtree:true});
 document.addEventListener('change',e=>{if(e.target?.id==='languageSelect')applyLanguage(e.target.value);});
 document.addEventListener('DOMContentLoaded',()=>applyLanguage(localStorage.getItem(storageKey)||'ar'));
 // Also apply immediately when this script is loaded after the page markup.
 applyLanguage(localStorage.getItem(storageKey)||'ar');
 window.CHIKO_SET_LANGUAGE=applyLanguage;
})();

// Compact PathID panel and one-tap file replacement.
document.addEventListener('DOMContentLoaded',()=>{
 const toggle=document.getElementById('togglePathList');
 const panel=document.getElementById('pathListPanel');
 const label=document.getElementById('pathToggleText');
 const lang=()=>localStorage.getItem('chiko_uabe_language')||'ar';
 const labels={ar:['إظهار قائمة PathID','إخفاء قائمة PathID'],en:['Show PathID list','Hide PathID list']};
 function refresh(){if(!toggle||!panel)return;const hidden=panel.hidden;toggle.setAttribute('aria-expanded',String(!hidden));if(label)label.textContent=(labels[lang()]||labels.ar)[hidden?0:1];}
 if(toggle&&panel){toggle.addEventListener('click',()=>{panel.hidden=!panel.hidden;refresh();if(!panel.hidden)panel.scrollIntoView({behavior:'smooth',block:'nearest'});});refresh();}
 document.querySelectorAll('#languageSelect').forEach(s=>s.addEventListener('change',()=>setTimeout(refresh,0)));
 const changeButton=document.getElementById('changeFileButton');
 const changeInput=document.getElementById('changeUnityFile');
 const changeForm=document.getElementById('changeFileForm');
 if(changeButton&&changeInput&&changeForm){changeButton.addEventListener('click',()=>changeInput.click());changeInput.addEventListener('change',()=>{if(changeInput.files&&changeInput.files.length)changeForm.submit();});}
 const initial=document.getElementById('initialUnityFile');
 const initialName=document.getElementById('initialFileName');
 const drop=document.getElementById('initialFileDrop');
 const submit=document.getElementById('initialUploadSubmit');
 const formatSize=bytes=>bytes<1024*1024?`${(bytes/1024).toFixed(1)} KB`:`${(bytes/1024/1024).toFixed(2)} MB`;
 const updateFile=()=>{
  const file=initial?.files?.[0];
  const isEnglish=(localStorage.getItem('chiko_uabe_language')||'ar')==='en';
  if(initialName)initialName.textContent=file?`${file.name} · ${formatSize(file.size)}`:(isEnglish?'No file selected yet':'لم يتم اختيار ملف بعد');
  if(drop)drop.classList.toggle('has-file',!!file);
  if(submit){submit.disabled=!file;submit.innerHTML=file?(isEnglish?'Upload file and start <span>→</span>':'تحميل الملف وبدء العمل <span>←</span>'):(isEnglish?'Choose a file to continue <span>→</span>':'اختر ملفًا للمتابعة <span>←</span>');}
 };
 if(initial){
  initial.addEventListener('change',updateFile);
  if(drop){
   ['dragenter','dragover'].forEach(type=>drop.addEventListener(type,event=>{event.preventDefault();drop.classList.add('is-dragging');}));
   ['dragleave','dragend','drop'].forEach(type=>drop.addEventListener(type,event=>{event.preventDefault();drop.classList.remove('is-dragging');}));
   drop.addEventListener('drop',event=>{const files=event.dataTransfer?.files;if(files?.length){try{initial.files=files;}catch(_){return;}updateFile();}});
   drop.addEventListener('keydown',event=>{if(event.key==='Enter'||event.key===' '){event.preventDefault();initial.click();}});
  }
  document.querySelectorAll('#languageSelect').forEach(select=>select.addEventListener('change',updateFile));
  updateFile();
 }
});
