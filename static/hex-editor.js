
(() => {
 "use strict";
 const $=id=>document.getElementById(id);
 const rows=$("hexRows");
 if(!rows)return;

 const state={offset:0,size:0,bytes:new Map(),original:new Map(),selected:null,nibble:0,undo:[],clipboard:[],searchHits:[],searchIndex:-1,currentMatch:null,searchNeedleHex:"",loading:false};
 const PAGE=512;
 const BYTES_PER_ROW=16;
 const tr=(ar,en)=>((localStorage.getItem("chiko_uabe_language")||"ar")==="en"?en:ar);
 const status=(ar,en)=>{$("hexStatus").textContent=tr(ar,en);};
 const hex=n=>n.toString(16).padStart(2,"0").toUpperCase();
 const formatOffset=n=>n.toString(16).padStart(8,"0").toUpperCase();
 const dirty=()=>state.bytes.size>0;

 function getByte(offset){
  return state.bytes.has(offset)?state.bytes.get(offset):state.original.get(offset);
 }

 function setStatus(){
  status(dirty()?`توجد ${state.bytes.size} تعديلات غير محفوظة`:`جاهز · ${state.size.toLocaleString()} بايت`,dirty()?`${state.bytes.size} unsaved byte changes`:`Ready · ${state.size.toLocaleString()} bytes`);
  $("hexUndo").disabled=!state.undo.length;
 }

 function updateFindNext(){
  const button=$("hexFindNext");
  if(button)button.disabled=!state.searchHits.length;
 }

 function downloadCurrent(){
  try{
   let frame=$("hexDownloadFrame");
   if(!frame){
    frame=document.createElement("iframe");
    frame.id="hexDownloadFrame";
    frame.name="hexDownloadFrame";
    frame.hidden=true;
    document.body.appendChild(frame);
   }

   const form=document.createElement("form");
   form.method="POST";
   form.action="/download-current";
   form.target="hexDownloadFrame";
   form.hidden=true;

   const csrf=document.createElement("input");
   csrf.type="hidden";
   csrf.name="csrf";
   csrf.value=$("hexSaveForm").elements.csrf.value;
   form.appendChild(csrf);

   document.body.appendChild(form);
   form.submit();
   form.remove();
   status("جارٍ تجهيز تنزيل النسخة…","Preparing file download…");
  }catch(e){
   alert(tr("تعذر بدء تنزيل الملف. حاول مرة أخرى.","Could not start the file download. Please try again."));
  }
 }

 async function load(offset){
  offset=Math.max(0,Math.min(Math.floor(offset/PAGE)*PAGE,Math.max(0,state.size-1)));
  state.loading=true;
  rows.innerHTML=`<div class="hex-loading">${tr("جارٍ تحميل البيانات…","Loading data…")}</div>`;

  try{
   const response=await fetch(`/hex-data?offset=${offset}&length=${PAGE}`,{credentials:"same-origin"});
   if(!response.ok)throw new Error("تعذر قراءة الملف");

   const data=await response.json();
   state.offset=data.offset;
   state.size=data.size;

   const raw=data.data.match(/../g)||[];
   state.original.clear();
   raw.forEach((v,i)=>state.original.set(state.offset+i,parseInt(v,16)));

   $("hexSize").textContent=`${state.size.toLocaleString()}${tr(" بايت"," bytes")}`;
   if(data.filename)$("hexFilename").textContent=data.filename;
   $("hexOffset").value=state.offset.toString(16);

   render();
   setStatus();

   const pageNumber=Math.floor(state.offset/PAGE)+1;
   const totalPages=Math.max(1,Math.ceil(state.size/PAGE));
   const pageText=tr(`الجزء ${pageNumber} من ${totalPages}`,`Part ${pageNumber} of ${totalPages}`);

   $("hexPageLabel").textContent=pageText;
   $("hexPageBottom").textContent=pageText;

   $("hexPrev").disabled=$("hexPrevBottom").disabled=state.offset<=0;
   $("hexNext").disabled=$("hexNextBottom").disabled=state.offset+PAGE>=state.size;

   rows.scrollTop=0;
  }catch(e){
   rows.innerHTML=`<div class="hex-loading">${e.message}</div>`;
  }finally{
   state.loading=false;
  }
 }

 function render(){
  const frag=document.createDocumentFragment();
  const count=state.original.size;

  for(let start=0;start<count;start+=BYTES_PER_ROW){
   const line=state.offset+start;
   const row=document.createElement("div");
   row.className="hex-row";
   row.dataset.rowOffset=String(line);

   const off=document.createElement("span");
   off.className="hex-address";
   off.textContent=formatOffset(line);
   row.appendChild(off);

   const bytes=document.createElement("div");
   bytes.className="hex-byte-grid";
   const rowValues=[];

   for(let i=0;i<BYTES_PER_ROW&&start+i<count;i++){
    const pos=line+i;
    const val=getByte(pos);
    rowValues.push(val);

    const cell=document.createElement("button");
    cell.type="button";
    cell.className="hex-byte"+
     (state.selected===pos?" selected":"")+
     (state.bytes.has(pos)?" modified":"")+
     (state.currentMatch&&pos>=state.currentMatch.offset&&pos<state.currentMatch.offset+state.currentMatch.length?" search-hit":"");

    cell.textContent=hex(val);
    cell.dataset.offset=pos;
    cell.setAttribute("aria-label",`Offset ${pos}, ${hex(val)}`);

    cell.addEventListener("click",()=>{
     if(state.selected===pos){
      const entered=window.prompt(
       tr("أدخل قيمة HEX من رقمين لهذا البايت (مثال: 2E):","Enter a two-digit HEX value for this byte (example: 2E):"),
       hex(getByte(pos))
      );

      if(entered===null)return;
      const clean=entered.trim();

      if(!/^[0-9a-f]{2}$/i.test(clean)){
       alert(tr("القيمة غير صحيحة. أدخل رقمين HEX فقط.","Invalid value. Enter exactly two HEX digits."));
       return;
      }

      const value=parseInt(clean,16);
      const old=getByte(pos);

      if(value!==old){
       state.undo.push({offset:pos,had:state.bytes.has(pos),value:state.bytes.get(pos)});
       state.bytes.set(pos,value);
       render();
       setStatus();
      }
     }else{
      select(pos);
     }
    });

    bytes.appendChild(cell);
   }

   const evenZeros=rowValues.filter((_,i)=>i%2===1&&rowValues[i]===0).length;
   const oddZeros=rowValues.filter((_,i)=>i%2===0&&rowValues[i]===0).length;
   let ascii="";

   if(rowValues.length>=4&&evenZeros>=Math.floor(rowValues.length/4)){
    for(let i=0;i<rowValues.length;i+=2){
     const c=rowValues[i];
     if(c===0)continue;
     ascii+=c>=32&&c<=126?String.fromCharCode(c):"·";
    }
   }else if(rowValues.length>=4&&oddZeros>=Math.floor(rowValues.length/4)){
    for(let i=1;i<rowValues.length;i+=2){
     const c=rowValues[i];
     if(c===0)continue;
     ascii+=c>=32&&c<=126?String.fromCharCode(c):"·";
    }
   }else{
    ascii=rowValues.map(v=>v>=32&&v<=126?String.fromCharCode(v):(v===0?" ":"·")).join("");
   }

   const asciiEl=document.createElement("div");
   asciiEl.className="hex-ascii";
   asciiEl.textContent=ascii;

   row.append(bytes,asciiEl);
   frag.appendChild(row);
  }

  rows.replaceChildren(frag);
  $("hexPageInfo").textContent=`0x${formatOffset(state.offset)} – 0x${formatOffset(state.offset+count)}`;
  updateSelection();
 }

 function select(pos){
  state.selected=pos;
  state.nibble=0;

  rows.querySelectorAll(".hex-byte.selected").forEach(el=>el.classList.remove("selected"));
  const cell=rows.querySelector(`[data-offset="${pos}"]`);
  cell?.classList.add("selected");

  updateSelection();
  rows.focus();
 }

 function updateSelection(){
  $("hexSelection").textContent=state.selected===null
   ?tr("لم يتم تحديد بايت","No byte selected")
   :`Offset 0x${formatOffset(state.selected)} · ${hex(getByte(state.selected)??0)}`;
 }

 function editNibble(char){
  if(state.selected===null||!/^[0-9a-f]$/i.test(char))return;

  const pos=state.selected;
  const old=getByte(pos);
  if(old===undefined)return;

  state.undo.push({offset:pos,had:state.bytes.has(pos),value:state.bytes.get(pos)});

  const digit=parseInt(char,16);
  const value=state.nibble===0?((digit<<4)|(old&15)):((old&240)|digit);

  state.bytes.set(pos,value);
  state.nibble=state.nibble===0?1:0;

  if(state.nibble===0)state.selected=Math.min(pos+1,state.offset+state.original.size-1);

  render();
  setStatus();
 }

 document.addEventListener("keydown",e=>{
  if(e.target.matches("input,select,textarea")||$("hexSearchDialog").open||$("hexResultsDialog").open)return;

  if(/^[0-9a-f]$/i.test(e.key)){
   e.preventDefault();
   editNibble(e.key);
  }else if(e.key==="ArrowRight"&&state.selected!==null){
   e.preventDefault();
   select(Math.min(state.size-1,state.selected+1));
  }else if(e.key==="ArrowLeft"&&state.selected!==null){
   e.preventDefault();
   select(Math.max(0,state.selected-1));
  }
 });

 const previousPage=()=>load(Math.max(0,state.offset-PAGE));
 const nextPage=()=>load(Math.min(Math.max(0,state.size-1),state.offset+PAGE));

 $("hexPrev").addEventListener("click",previousPage);
 $("hexNext").addEventListener("click",nextPage);
 $("hexPrevBottom").addEventListener("click",previousPage);
 $("hexNextBottom").addEventListener("click",nextPage);

 $("hexGo").addEventListener("click",()=>{
  const v=$("hexOffset").value.trim();
  const n=parseInt(v,16);
  if(Number.isFinite(n))load(Math.max(0,Math.min(state.size-1,n)));
 });

 $("hexOffset").addEventListener("keydown",e=>{
  if(e.key==="Enter")$("hexGo").click();
 });

 $("hexUndo").addEventListener("click",()=>{
  const item=state.undo.pop();
  if(!item)return;

  if(item.had)state.bytes.set(item.offset,item.value);
  else state.bytes.delete(item.offset);

  render();
  setStatus();
 });

 $("hexCopy").addEventListener("click",async()=>{
  if(state.selected===null)return;

  const vals=[];
  for(let i=0;i<16&&state.selected+i<state.size;i++){
   const v=getByte(state.selected+i);
   if(v===undefined)break;
   vals.push(v);
  }

  const text=vals.map(hex).join(" ");

  try{
   await navigator.clipboard.writeText(text);
   status("تم نسخ البيانات","Bytes copied");
  }catch(e){
   status("تعذر النسخ","Copy unavailable");
  }
 });

 $("hexPaste").addEventListener("click",async()=>{
  if(state.selected===null)return;

  try{
   const text=await navigator.clipboard.readText();
   const parts=text.trim().split(/[\s,]+/);

   if(!parts.length||parts.some(x=>!/^[0-9a-f]{2}$/i.test(x)))throw new Error();

   parts.forEach((p,i)=>{
    const pos=state.selected+i;
    if(pos<state.size){
     state.undo.push({offset:pos,had:state.bytes.has(pos),value:state.bytes.get(pos)});
     state.bytes.set(pos,parseInt(p,16));
    }
   });

   render();
   setStatus();
  }catch(e){
   status("تعذر اللصق: انسخ بايتات HEX أولاً","Paste failed: copy HEX bytes first");
  }
 });

 $("hexSave").addEventListener("click",async()=>{
  if(!dirty()){
   const filename=$("hexFilename").textContent.trim();
   status(`جارٍ تنزيل آخر نسخة محفوظة${filename?` (${filename})`:""}…`,`Downloading the latest saved copy${filename?` (${filename})`:""}…`);
   downloadCurrent();
   return;
  }

  if(!confirm(tr("سيتم إنشاء نسخة جديدة من الملف بالتعديلات ثم تنزيلها. متابعة؟","A new file copy will be created with these changes and then downloaded. Continue?")))return;

  const entries=Array.from(state.bytes.entries()).sort((a,b)=>a[0]-b[0]);
  const patches=[];
  let run=null;

  for(const [offset,value] of entries){
   if(!run||offset!==run.offset+run.length){
    if(run)patches.push(run);
    run={offset,length:0,hex:""};
   }
   run.hex+=hex(value);
   run.length++;
  }

  if(run)patches.push(run);

  const body=new URLSearchParams();
  body.set("csrf",$("hexSaveForm").elements.csrf.value);
  body.set("patches",JSON.stringify(patches));

  $("hexSave").disabled=true;
  status("جارٍ حفظ التعديلات…","Saving changes…");

  try{
   const res=await fetch("/hex-save",{
    method:"POST",
    body,
    credentials:"same-origin",
    headers:{"Accept":"application/json"}
   });

   let data;
   try{
    data=await res.json();
   }catch(_){
    throw new Error(tr("استجابة غير مفهومة من الخادم. حدّث الصفحة ثم حاول مجددًا.","Unexpected server response. Refresh and try again."));
   }

   if(!res.ok||!data.ok)throw new Error(data.error||"Save failed");

   state.bytes.clear();
   state.original.clear();
   state.undo=[];
   $("hexFilename").textContent=data.filename;

   await load(state.offset);

   status(`تم حفظ النسخة ${data.filename}، جارٍ فتح نافذة التنزيل…`,`Saved as ${data.filename}. Starting download…`);
   downloadCurrent();

  }catch(e){
   alert(e.message);
   setStatus();
  }finally{
   $("hexSave").disabled=false;
  }
 });

 const openSearch=()=>{
  $("hexSearchDialog").showModal();
 };

 $("hexOpenSearch").addEventListener("click",openSearch);
 $("hexHomeSearch").addEventListener("click",openSearch);

 $("hexHomeContent").addEventListener("click",()=>{
  $("hexContentPanel").hidden=false;
  $("hexContentPanel").scrollIntoView({behavior:"smooth",block:"start"});
 });

 // الانتقال إلى نتيجة بحث محددة وإظهارها داخل محرر HEX.
 async function jumpToMatch(index){
  if(!state.searchHits.length)return;

  index=(index+state.searchHits.length)%state.searchHits.length;
  state.searchIndex=index;

  const offset=state.searchHits[index];
  const length=state.searchNeedleHex.length/2;

  state.currentMatch={offset,length};

  await load(offset);
  select(offset);
  render();

  const target=rows.querySelector(`[data-offset="${offset}"]`);

  if(target){
   const row=target.closest(".hex-row");

   if(row){
    const rowRect=row.getBoundingClientRect();
    const rowsRect=rows.getBoundingClientRect();
    const top=rows.scrollTop+(rowRect.top-rowsRect.top);

    rows.scrollTo({
     top:Math.max(0,top-(rows.clientHeight-row.offsetHeight)/2),
     behavior:"smooth"
    });
   }

   target.classList.add("selected","search-hit");
  }

  const hint=$("hexReplaceHint");
  if(hint){
   hint.textContent=tr(
    `تم تحديد النتيجة ${index+1} من ${state.searchHits.length} عند 0x${formatOffset(offset)}.`,
    `Match ${index+1} of ${state.searchHits.length} selected at 0x${formatOffset(offset)}.`
   );
  }

  updateFindNext();
 }

 // FIND NEXT: ينتقل إلى النتيجة التالية دون تنفيذ بحث جديد.
 const findNextButton=$("hexFindNext");

 if(findNextButton){
  findNextButton.disabled=true;

  findNextButton.addEventListener("click",async()=>{
   if(!state.searchHits.length)return;

   const nextIndex=state.searchIndex+1;
   await jumpToMatch(nextIndex);
  });
 }

 $("hexFind").addEventListener("click",async()=>{
  const query=$("hexSearchValue").value.trim();

  if(!query){
   alert(tr("اكتب كلمة البحث أولاً.","Enter a search term first."));
   return;
  }

  const params=new URLSearchParams({
   mode:$("hexSearchMode").value,
   q:query,
   width:$("hexSearchWidth").value,
   endian:$("hexEndian").value
  });

  const findButton=$("hexFind");
  findButton.disabled=true;
  findButton.textContent=tr("جارٍ البحث…","Searching…");

  try{
   const res=await fetch("/hex-search?"+params,{credentials:"same-origin"});
   const data=await res.json();

   if(!res.ok||!data.ok)throw new Error(data.error||"Search failed");

   state.searchHits=[...data.matches].sort((a,b)=>a-b);
   state.searchIndex=-1;
   state.currentMatch=null;
   state.searchNeedleHex=data.needle;

   updateFindNext();

   const replaceable=["string","hex","hex_constant"].includes($("hexSearchMode").value);

   $("hexReplaceOne").disabled=true;
   $("hexReplaceAll").disabled=!replaceable||!data.matches.length;

   const results=$("hexSearchResults");
   results.replaceChildren();

   $("hexResultsSummary").textContent=
    tr(
     `تم العثور على ${data.count} نتيجة مرتبة حسب موقعها في الملف.`,
     `Found ${data.count} matches, sorted by file position.`
    )+
    (data.truncated?tr(" (النتائج المعروضة محدودة)"," (results are limited)"):"");

   if(!data.matches.length){
    const empty=document.createElement("div");
    empty.className="hex-empty-results";
    empty.textContent=tr("لم يتم العثور على نتائج مطابقة.","No matching results found.");
    results.append(empty);
   }else{
    const list=document.createElement("div");
    list.className="hex-hit-list";

    const previewMap=new Map((data.previews||[]).map(item=>[item.offset,item.preview]));

    state.searchHits.forEach((offset,i)=>{
     const card=document.createElement("button");
     card.type="button";
     card.className="hex-hit-card";

     const top=document.createElement("span");
     top.className="hex-hit-offset";
     top.textContent=`${tr("النتيجة","MATCH")} ${i+1} · 0x${formatOffset(offset)}`;

     const preview=document.createElement("span");
     preview.className="hex-hit-preview";

     const sample=previewMap.get(offset)||tr("لا توجد معاينة نصية","No text preview");
     const q=$("hexSearchMode").value==="string"?query:"";
     const at=q?sample.toLowerCase().indexOf(q.toLowerCase()):-1;

     if(at>=0){
      preview.append(document.createTextNode(sample.slice(0,at)));

      const mark=document.createElement("mark");
      mark.textContent=sample.slice(at,at+q.length);

      preview.append(mark,document.createTextNode(sample.slice(at+q.length)));
     }else{
      preview.textContent=sample;
     }

     const action=document.createElement("span");
     action.className="hex-hit-action";
     action.textContent=tr("اضغط للتحديد والانتقال إلى موضع النص","Tap to select and jump to this text");

     card.append(top,preview,action);

     card.addEventListener("click",async()=>{
      $("hexResultsDialog").close();

      $("hexReplaceOne").disabled=!replaceable;

      await jumpToMatch(i);
     });

     list.append(card);
    });

    results.append(list);
   }

   $("hexReplaceHint").textContent=replaceable
    ?tr("اختر نتيجة من القائمة لتعديلها، أو استبدل جميع النتائج.","Select a result to replace it, or replace all matches.")
    :tr("هذا النوع من البحث للعثور على القيم فقط.","This search is find-only.");

   $("hexSearchDialog").close();
   $("hexResultsDialog").showModal();

  }catch(e){
   alert(e.message);
  }finally{
   findButton.disabled=false;
   findButton.textContent=tr("عرض النتائج","Show results");
  }
 });

 $("hexResultsClose").addEventListener("click",()=>$("hexResultsDialog").close());

 $("hexResultsDialog").addEventListener("click",e=>{
  if(e.target===$("hexResultsDialog"))$("hexResultsDialog").close();
 });

 function encodeSearchValue(){
  const mode=$("hexSearchMode").value;
  const value=$("hexReplaceValue").value;

  if(!value)throw new Error(tr("اكتب النص الجديد أولاً.","Enter the replacement value first."));

  if(mode==="string"){
   return Array.from(new TextEncoder().encode(value),hex).join("");
  }

  if(mode==="hex"||mode==="hex_constant"){
   const compact=value.replace(/[\s,:_-]/g,"");

   if(!compact||compact.length%2||!/^[0-9a-f]+$/i.test(compact)){
    throw new Error(tr("أدخل قيمة HEX صحيحة.","Enter a valid HEX value."));
   }

   return compact.toUpperCase();
  }

  throw new Error(tr("الاستبدال متاح حاليًا للنصوص وقيم HEX فقط.","Replace currently supports strings and HEX values only."));
 }

 async function performReplace(all){
  const button=all?$("hexReplaceAll"):$("hexReplaceOne");

  try{
   if(!state.searchNeedleHex){
    throw new Error(tr("ابحث أولاً عن النص المطلوب.","Search for the target first."));
   }

   if(!all&&(!state.currentMatch||state.currentMatch.length!==state.searchNeedleHex.length/2)){
    throw new Error(tr("اختر نتيجة من قائمة نتائج البحث أولاً.","Select a search result first."));
   }

   // لا نضيف أصفارًا هنا ولا نمنع النص الأطول.
   // الخادم يتولى الحشو والتحقق من حدود الملف.
   const replacement=encodeSearchValue();

   if(all&&!confirm(tr(
    "سيتم استبدال جميع النتائج في الملف وإنشاء نسخة جديدة. متابعة؟",
    "All matches will be replaced in a new file copy. Continue?"
   )))return;

   const selectedOffset=state.currentMatch?state.currentMatch.offset:null;

   const body=new URLSearchParams();
   body.set("csrf",$("hexSaveForm").elements.csrf.value);
   body.set("needle",state.searchNeedleHex);
   body.set("replacement",replacement);
   body.set("all",all?"1":"0");

   if(!all)body.set("offset",String(selectedOffset));

   button.disabled=true;

   const res=await fetch("/hex-replace",{
    method:"POST",
    body,
    credentials:"same-origin",
    headers:{"Accept":"application/json"}
   });

   const data=await res.json();

   if(!res.ok||!data.ok)throw new Error(data.error||"Replace failed");

   $("hexResultsDialog").close();
   $("hexSearchDialog").close();

   state.bytes.clear();
   state.original.clear();
   state.undo=[];
   state.selected=null;
   state.currentMatch=null;
   state.searchHits=[];
   state.searchIndex=-1;
   state.searchNeedleHex="";

   updateFindNext();

   await load(0);

   status(
    `تم استبدال ${data.count} نتيجة وحفظ نسخة جديدة. اضغط حفظ لتنزيلها.`,
    `Replaced ${data.count} match(es) and saved a new copy. Press Save to download it.`
   );

  }catch(e){
   alert(e.message);
  }finally{
   $("hexReplaceOne").disabled=!state.currentMatch;
   $("hexReplaceAll").disabled=!state.searchHits.length||!state.searchNeedleHex;
   updateFindNext();
  }
 }

 $("hexReplaceOne").addEventListener("click",()=>performReplace(false));
 $("hexReplaceAll").addEventListener("click",()=>performReplace(true));

 $("hexSearchMode").addEventListener("change",()=>{
  const mode=$("hexSearchMode").value;

  $("hexSearchWidth").disabled=!(mode==="dec"||mode==="oct");
  $("hexEndian").disabled=!(mode==="dec"||mode==="oct"||mode==="float"||mode==="double");

  $("hexSearchValue").placeholder=
   mode==="string"?"bone":
   mode==="hex"||mode==="hex_constant"?"4D 5A 90":
   mode==="float"?"1.0":"القيمة";
 });

 function applyHexLanguage(lang){
  const en=lang==="en";

  const words={
   hexHomeSearch:en?"Search tools":"أدوات البحث والاستخراج",
   hexHomeContent:en?"Show file contents":"إظهار محتوى الملف",
   hexOpenSearch:en?"Search":"بحث",
   hexUndo:en?"Undo":"تراجع",
   hexCopy:en?"Copy":"نسخ",
   hexPaste:en?"Paste":"لصق",
   hexSave:en?"Save":"حفظ",
   hexPrev:en?"Previous":"السابق",
   hexNext:en?"Next":"التالي",
   hexGo:en?"Go":"انتقال",
   hexReplaceOne:en?"Replace selected":"استبدال النتيجة المحددة",
   hexReplaceAll:en?"Replace all":"استبدال الكل",
   hexFindNext:en?"Find next":"النتيجة التالية"
  };

  Object.entries(words).forEach(([id,value])=>{
   const el=$(id);
   if(!el)return;

   if(id==="hexHomeSearch"||id==="hexHomeContent"){
    const strong=el.querySelector("strong");
    if(strong)strong.textContent=value;

    const small=el.querySelector("small");
    if(small){
     small.textContent=id==="hexHomeSearch"
      ?(en?"Find text, view matches and jump to them":"ابحث عن النصوص واعرض النتائج وانتقل إليها")
      :(en?"Open the HEX editor and edit bytes":"فتح محرر HEX وتعديل البايتات");
    }
   }else if(["hexOpenSearch","hexUndo","hexCopy","hexPaste","hexSave"].includes(id)){
    const span=el.querySelector("span");
    if(span)span.textContent=value;
    el.title=value;
   }else{
    el.textContent=value;
   }
  });

  const labels={
   hexSearchMode:en
    ?["HEX Fragment","String","HEX Constant","DEC Constant","OCT Constant","Single precision","Double precision"]
    :["مقطع HEX","نص","قيمة HEX","قيمة عشرية","قيمة ثمانية","دقة مفردة","دقة مزدوجة"],

   hexSearchWidth:en
    ?["1 byte","2 bytes","4 bytes","8 bytes"]
    :["1 بايت","2 بايت","4 بايت","8 بايت"],

   hexEndian:en
    ?["Little endian","Big endian"]
    :["ترتيب صغير","ترتيب كبير"]
  };

  Object.entries(labels).forEach(([id,values])=>{
   const el=$(id);
   if(el)Array.from(el.options).forEach((o,i)=>{
    if(values[i])o.textContent=values[i];
   });
  });

  const textMap={
   ".hex-view-head span":en?["OFFSET","HEX BYTES","ASCII"]:["العنوان","بايتات HEX","النص"],
   ".hex-dialog-head h2":en?"Find in file":"البحث في الملف",
   ".hex-panel-title strong":en?["Search","Replace"]:["البحث","الاستبدال"],
   ".hex-panel-title small":en
    ?["Find every occurrence of the text","Search first, then select a result or replace all"]
    :["اعثر على كل المواضع التي تحتوي على النص","ابحث أولاً ثم اختر نتيجة أو استبدل جميع النتائج"],

   "#hexFind":en?"Show results":"عرض النتائج",
   "#hexFindNext":en?"Find next":"النتيجة التالية",
   "#hexReplaceOne":en?"Replace selected":"استبدال المحدد",
   "#hexReplaceAll":en?"Replace all":"استبدال الكل",

   'label[for="hexSearchMode"]':en?"Search type":"نوع البحث",
   'label[for="hexSearchValue"]':en?"Value":"القيمة",
   'label[for="hexReplaceValue"]':en?"Replace with":"استبدال بـ",
   'label[for="hexSearchWidth"]':en?"Value size":"حجم القيمة",
   'label[for="hexEndian"]':en?"Byte order":"ترتيب البايتات",

   ".hex-help":en
    ?"Select a byte and type two HEX digits to edit it. Use Previous and Next to move through pages. Changes are saved to a new copy."
    :"اختر بايتًا واكتب رقمين HEX لتعديله. استخدم السابق والتالي للتنقل بين الأجزاء. تُحفظ التعديلات في نسخة جديدة.",

   ".hex-view-foot #hexSelection":en?"No byte selected":"لم يتم تحديد بايت"
  };

  textMap["#hexResultsDialog h2"]=en?"Search results":"نتائج البحث";
  textMap["#hexResultsDialog .hex-panel-title strong"]=en?"Replace text":"استبدال النص";
  textMap["#hexResultsDialog .hex-panel-title small"]=en
   ?"Select a result, then enter replacement text."
   :"اختر نتيجة من القائمة ثم اكتب النص البديل.";

  textMap["#hexResultsDialog label[for=hexReplaceValue]"]=en
   ?"Replace selected text with"
   :"استبدال النص المحدد بـ";

  textMap["#hexResultsClose"]="×";

  textMap["#hexResultsDialog .hex-empty-results"]=en
   ?"Enter a term and tap Show results."
   :"اكتب كلمة ثم اضغط عرض النتائج.";

  Object.entries(textMap).forEach(([selector,value])=>{
   document.querySelectorAll(selector).forEach((el,i)=>{
    el.textContent=Array.isArray(value)?value[i]:value;
   });
  });
 }

 document.addEventListener("change",e=>{
  if(e.target?.id==="languageSelect")applyHexLanguage(e.target.value);
 });

 applyHexLanguage(localStorage.getItem("chiko_uabe_language")||"ar");

 const oldLanguageSetter=window.CHIKO_SET_LANGUAGE;

 if(typeof oldLanguageSetter==="function"){
  window.CHIKO_SET_LANGUAGE=function(lang){
   oldLanguageSetter(lang);
   applyHexLanguage(lang);
  };
 }

 $("hexSearchMode").dispatchEvent(new Event("change"));
 updateFindNext();
 load(0);
})();
