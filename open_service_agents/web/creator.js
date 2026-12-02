/* Invitation capabilities stay in tab memory. Creator text never becomes executable markup. */
(() => {
  'use strict';
  const $=s=>document.querySelector(s);
  const node=(tag,text,cls)=>{const e=document.createElement(tag);if(text!==undefined)e.textContent=text;if(cls)e.className=cls;return e;};
  let access='', project=null, active='brief', selectedSection='', sectionArtifact=null, previewUrl=null;
  const dirty=new Set(), snapshots=new Map(), requestKeys=new Map(), formContexts=new Map();
  function notice(text,error=false){$('#portal-notice').textContent=text;$('#portal-notice').classList.toggle('error',error);}
  function safe(fn){return async e=>{e?.preventDefault();const form=e?.currentTarget?.matches('form')?e.currentTarget:null;const control=e?.currentTarget?.matches('button')?e.currentTarget:e?.currentTarget?.querySelector('button');if(control)control.disabled=true;if(form){form.inert=true;form.setAttribute('aria-busy','true');}try{await fn(e);}catch(err){notice(err.message,true);}finally{if(control)control.disabled=form?.id==='creator-approval-form'&&!!project?.draft?.approved;if(form){form.inert=false;form.removeAttribute('aria-busy');}}};}
  async function api(action,data){
    const response=await fetch('/creator-api/'+action,{method:data===undefined?'GET':'POST',headers:{'Authorization':'Bearer '+access,'Content-Type':'application/json'},body:data===undefined?undefined:JSON.stringify(data)});
    const result=await response.json();
    if(response.status===401){access='';$('#portal-workspace').hidden=true;$('#portal-lock').hidden=false;$('#portal-refresh').hidden=true;$('#saved-preview').close();}
    if(!response.ok)throw Error(response.status===401?'This invitation expired or was revoked. Ask your collaborator for a fresh link.':result.error||'Could not save. Your text is still here.');
    return result;
  }
  function formValues(form){return JSON.stringify([...new FormData(form)].map(([k,v])=>[k,typeof v==='string'?v:{name:v.name,size:v.size}]));}
  function markSaved(form){snapshots.set(form.id,formValues(form));dirty.delete(form.id);const state=form.querySelector('.form-save-state');if(state)state.textContent='Saved';}
  function track(form){form.addEventListener('input',()=>{const changed=formValues(form)!==snapshots.get(form.id);if(changed)dirty.add(form.id);else dirty.delete(form.id);const state=form.querySelector('.form-save-state');if(state)state.textContent=changed?'Unsaved changes':'Saved';});markSaved(form);}
  for(const form of document.querySelectorAll('#portal-workspace form'))track(form);
  function canLeave(){return !dirty.size||window.confirm('You have unsaved changes. Leave this section and keep them here?');}
  function show(panel){if(panel!==active&&!canLeave())return;active=panel;document.querySelectorAll('.portal-panel').forEach(e=>e.hidden=e.id!=='panel-'+panel);document.querySelectorAll('#portal-nav button').forEach(b=>{if(b.dataset.panel===panel)b.setAttribute('aria-current','page');else b.removeAttribute('aria-current');});}
  $('#portal-nav').addEventListener('click',e=>{const button=e.target.closest('[data-panel]');if(button)show(button.dataset.panel);});
  $('#go-to-material').addEventListener('click',()=>show('material'));
  window.addEventListener('beforeunload',e=>{if(dirty.size){e.preventDefault();e.returnValue='';}});
  function fill(form,values){for(const [name,value] of Object.entries(values))if(form.elements[name])form.elements[name].value=value??'';markSaved(form);}
  function paintBrief(){
    if(dirty.has('creator-brief-form'))return;
    const p=project, kit=p.creative_brief||{}, design=p.design||{};
    fill($('#creator-brief-form'),{...p,...kit,palette:design.palette||'auto',layout:design.layout||'editorial',accent:design.accent||'',creator_label:design.creator_label||''});
    formContexts.set('creator-brief-form',{version:p.version});
  }
  function paintSources(){const target=$('#creator-sources');target.replaceChildren();$('#material-count').textContent=String(project.sources.length);
    if(!dirty.has('creator-material-form'))formContexts.set('creator-material-form',{version:project.version});
    for(const source of project.sources){const d=node('details',undefined,'source-item');d.append(node('summary',source.title),node('p',source.text));target.append(d);}
    if(!project.sources.length)target.append(node('p','Your notes, examples and transcripts will appear here.','empty'));
  }
  function renderText(target,text){target.replaceChildren();for(const paragraph of text.split(/\n\s*\n/)){if(!paragraph.trim())continue;const heading=paragraph.match(/^#{1,6}\s+([^\n]+)$/);target.append(node(heading?'h3':'p',heading?heading[1]:paragraph));}}
  function livePreview(){const f=$('#creator-section-form');$('#live-section-title').textContent=f.elements.title.value;renderText($('#live-section-body'),f.elements.body.value);}
  function fillSection(stage){
    if(dirty.has('creator-section-form')&&!window.confirm('Discard your unsaved section edits?')){$('#section-choice').value=selectedSection;return;}
    selectedSection=stage;sectionArtifact=project.draft?.sections[stage];if(!sectionArtifact)return;
    const learning=sectionArtifact.learning||{};
    fill($('#creator-section-form'),{...sectionArtifact,outcome:learning.outcome||'',exercise:learning.exercise||'',steps:(learning.steps||[]).join('\n'),checks:(learning.checks||[]).join('\n'),concepts:(learning.concepts||[]).join('\n')});livePreview();
    formContexts.set('creator-section-form',{version:project.version,job_id:project.draft.id,digest:project.draft.digest,stage,citations:sectionArtifact.citations});
  }
  function paintProduct(){
    const draft=project.draft, target=$('#product-status');target.replaceChildren();
    $('#product-editing').hidden=!draft||draft.state!=='ready';
    if(!draft){target.append(node('h2','Your product starts with your material.'),node('p','Save your direction and notes. The team will prepare your next draft.'));return;}
    const state=draft.approved?'Approved by you':draft.state==='ready'?'Ready for your review':draft.state==='failed'?'Draft needs attention':'Your draft is being made';
    target.append(node('span',state,'pill'),node('h2',project.product_title));
    if(draft.provider==='demo')target.append(node('p','Test fixture · for reviewing the workflow, never for sale.','quiet-note'));
    if(draft.state==='failed')target.append(node('p','The team needs to check generation before your draft can continue.'));
    if(draft.state!=='ready')return;
    const choices=$('#section-choice');choices.replaceChildren();
    for(const [stage,item] of Object.entries(draft.sections).sort(([a],[b])=>a==='transformation'?-1:b==='transformation'?1:Number(a.split('_')[1])-Number(b.split('_')[1]))){const option=node('option',item.title);option.value=stage;choices.append(option);}
    const stage=draft.sections[selectedSection]?selectedSection:Object.keys(draft.sections)[0];choices.value=stage;
    if(!dirty.has('creator-section-form'))fillSection(stage);
    $('#creator-approval-form button').disabled=draft.approved;
    $('#creator-approval-form button').textContent=draft.approved?'Edition approved':'Approve this edition';
  }
  function paintConversation(){
    const target=$('#creator-messages'),atBottom=target.scrollHeight-target.scrollTop-target.clientHeight<80;
    target.replaceChildren();
    for(const m of project.messages){const row=node('article',undefined,'message message-'+m.actor);row.append(node('small',m.actor==='creator'?'You':m.actor==='operator'?'sW1TE team':'Automated assistant'),node('p',m.body),node('time',new Date(m.created*1000).toLocaleString()));target.append(row);}
    if(!project.messages.length)target.append(node('p','Questions, ideas or changes? Start here.','empty'));
    if(atBottom)target.scrollTop=target.scrollHeight;
    $('#conversation-count').textContent=project.meetings.some(m=>m.state==='requested')?'•':'';
    const waiting=project.assistant.some(t=>['queued','running'].includes(t.state));
    $('#assistant-status').textContent=waiting?'Assistant reply queued for team review…':project.assistant[0]?.state==='failed'?'The team will answer; assistant unavailable.':project.assistant[0]?.state==='draft'?'Reply draft awaiting the team.':'';
    const meetings=$('#creator-meetings');meetings.replaceChildren();
    for(const m of project.meetings){const card=node('section',undefined,'glass meeting-card');card.append(node('span',m.state==='requested'?'Awaiting operator availability':m.state,'pill'),node('h3',m.topic),node('p',m.preferences+' · '+m.timezone));
      if(m.starts)card.append(node('p',new Date(m.starts).toLocaleString(undefined,{timeZone:m.timezone})+' – '+new Date(m.ends).toLocaleTimeString(undefined,{timeZone:m.timezone})+' · '+m.timezone));
      if(m.location){if(m.location.startsWith('https://')){const link=node('a','Open meeting link ↗');link.href=m.location;link.target='_blank';link.rel='noreferrer';card.append(link);}else card.append(node('p',m.location));}
      if(m.response)card.append(node('p',m.response));meetings.append(card);
    }
  }
  function paint(){
    $('#product-name').textContent=project.product_title;$('#product-audience').textContent=project.audience;$('#creator-greeting').textContent='MADE WITH '+project.name.toUpperCase();$('#book-title').textContent=project.product_title;$('#book-credit').textContent=project.design?.creator_label||project.name;$('#brief-state').textContent='Your direction';
    const colours={ocean:'#215ca8',forest:'#176653',clay:'#a4402a',violet:'#6643a4',amber:'#875304',slate:'#344e65'};
    document.documentElement.style.setProperty('--creator-accent',project.design?.accent||colours[project.design?.palette]||'#215ca8');
    paintBrief();paintSources();paintProduct();paintConversation();
  }
  async function unlock(value){
    const clean=value.trim();access=clean.includes('#')?clean.slice(clean.lastIndexOf('#')+1):clean;
    if(!/^[A-Za-z0-9_-]{43}$/.test(access))throw Error('Use the complete private invitation link from your collaborator.');
    const incoming=await api('workspace');
    if(project&&incoming.id!==project.id){
      if(dirty.size&&!window.confirm('Open a different collaboration and discard unsaved work from this one?')){access='';return;}
      dirty.clear();snapshots.clear();formContexts.clear();requestKeys.clear();selectedSection='';sectionArtifact=null;
      for(const form of document.querySelectorAll('#portal-workspace form')){form.reset();markSaved(form);}
      $('#saved-preview').close();$('#edition-frame').srcdoc='';if(previewUrl){URL.revokeObjectURL(previewUrl);previewUrl=null;}
    }
    project=incoming;paint();show('brief');$('#portal-lock').hidden=true;$('#portal-workspace').hidden=false;$('#portal-refresh').hidden=false;$('#portal-key').value='';
    $('#creator-meeting-form').elements.timezone.value=Intl.DateTimeFormat().resolvedOptions().timeZone||'UTC';markSaved($('#creator-meeting-form'));notice('Your workspace is open.');
  }
  $('#portal-unlock').addEventListener('submit',safe(()=>unlock($('#portal-key').value)));
  $('#portal-refresh').addEventListener('click',safe(async()=>{if(dirty.size&&!window.confirm('Reload saved work and discard unsaved edits? Copy anything you want to keep first.'))return;const workspace = $('#portal-workspace');
    workspace.inert = true;
    try {
      const latest=await api('workspace');dirty.clear();for(const form of document.querySelectorAll('#portal-workspace form')){form.reset();markSaved(form);}project=latest;paint();$('#creator-meeting-form').elements.timezone.value=Intl.DateTimeFormat().resolvedOptions().timeZone||'UTC';markSaved($('#creator-meeting-form'));notice('Workspace refreshed.');
    } finally { workspace.inert = false; }
  }));
  function checkSectionSaved() {
    if (dirty.has('creator-section-form')) throw Error('Save your section edits in Product before changing the direction or material.');
  }
  $('#creator-brief-form').addEventListener('submit',safe(async e=>{
    checkSectionSaved();
    const f=Object.fromEntries(new FormData(e.target));const design={palette:f.palette,layout:f.layout};if(f.accent)design.accent=f.accent;if(f.creator_label)design.creator_label=f.creator_label;
    const creative_brief=Object.fromEntries(['voice','outcome','signature','visual_direction','avoid'].map(k=>[k,f[k]]));
    project=await api('brief',{...formContexts.get(e.target.id),product_title:f.product_title,audience:f.audience,problem:f.problem,design,creative_brief});markSaved(e.target);paint();notice('Direction saved. Changes will be used for the next draft.');
  }));
  $('#material-file').addEventListener('change',safe(async e=>{const file=e.target.files[0];if(!file)return;if(file.size>25000)throw Error('Choose a text document under 25 KB and split long material into notes.');const text=await file.text();if(text.length>5000)throw Error('Split this into notes of at most 5,000 characters.');$('#creator-material-form').elements.text.value=text;$('#creator-material-form').dispatchEvent(new Event('input',{bubbles:true}));}));
  $('#creator-material-form').addEventListener('submit',safe(async e=>{checkSectionSaved();const f=Object.fromEntries(new FormData(e.target));project=await api('material',{...formContexts.get(e.target.id),title:f.title,text:f.text,authorized:e.target.elements.authorized.checked});e.target.reset();markSaved(e.target);paint();notice('Material added. The team will use it in a new draft.');}));
  $('#section-choice').addEventListener('change',e=>fillSection(e.target.value));
  $('#creator-section-form').addEventListener('input',livePreview);
  $('#creator-section-form').addEventListener('submit',safe(async e=>{
    const f=Object.fromEntries(new FormData(e.target)),context=formContexts.get(e.target.id),artifact={title:f.title,body:f.body,citations:context.citations};
    const learning={outcome:f.outcome,exercise:f.exercise,steps:f.steps.split('\n').filter(s=>s.trim()),checks:f.checks.split('\n').filter(s=>s.trim()),concepts:f.concepts.split('\n').filter(s=>s.trim())};
    if(Object.values(learning).some(v=>Array.isArray(v)?v.length:v.trim()))artifact.learning=learning;
    project=await api('edit',{...context,artifact});markSaved(e.target);paint();notice('Revised edition saved. Your previous edition is preserved.');
  }));
  $('#show-saved-preview').addEventListener('click',safe(async()=>{if(dirty.has('creator-section-form'))throw Error('Save your section edits before previewing the saved edition.');const data=await api('preview');$('#edition-frame').srcdoc=data.html;$('#saved-preview').showModal();}));
  $('#close-saved-preview').addEventListener('click',()=>$('#saved-preview').close());
  $('#download-creator-pack').addEventListener('click',safe(async()=>{if(dirty.has('creator-section-form'))throw Error('Save your edits before downloading.');const response=await fetch('/creator-api/download',{headers:{Authorization:'Bearer '+access}});if(!response.ok)throw Error('Could not download this edition. Refresh and try again.');if(previewUrl)URL.revokeObjectURL(previewUrl);previewUrl=URL.createObjectURL(await response.blob());const a=node('a');a.href=previewUrl;a.download='creator-product-pack.zip';a.click();}));
  $('#creator-approval-form').addEventListener('submit',safe(async e=>{if(dirty.has('creator-section-form')||dirty.has('creator-brief-form')||dirty.has('creator-material-form'))throw Error('Save your product, direction and material changes before approving.');project=await api('approve',{version:project.version,job_id:project.draft.id,digest:project.draft.digest,note:e.target.elements.note.value});e.target.reset();markSaved(e.target);paint();notice('This exact edition is approved. Publication is handled separately by the team.');}));
  function requestKey(form){const signature=formValues(form);let saved=requestKeys.get(form.id);if(!saved||saved.signature!==signature){saved={signature,key:crypto.randomUUID()};requestKeys.set(form.id,saved);}return saved.key;}
  function mergeConversation(latest){project.messages=latest.messages;project.meetings=latest.meetings;project.assistant=latest.assistant;paintConversation();}
  $('#creator-message-form').addEventListener('submit',safe(async e=>{const result=await api('message',{body:e.target.elements.body.value,request_key:requestKey(e.target)});e.target.reset();markSaved(e.target);requestKeys.delete(e.target.id);mergeConversation(result);notice('Message saved.');}));
  $('#creator-meeting-form').addEventListener('submit',safe(async e=>{const result=await api('meeting',{...Object.fromEntries(new FormData(e.target)),request_key:requestKey(e.target)});const tz=e.target.elements.timezone.value;e.target.reset();e.target.elements.timezone.value=tz;markSaved(e.target);requestKeys.delete(e.target.id);mergeConversation(result);notice('Meeting requested. Waiting for the operator to confirm availability.');}));
  // Poll conversation only: never replace a creator's unsaved fields or the edition they are reviewing.
  setInterval(async()=>{if(!access||!project||document.hidden||active!=='conversation')return;try{const latest=await api('workspace');project.messages=latest.messages;project.meetings=latest.meetings;project.assistant=latest.assistant;paintConversation();}catch(err){notice(err.message,true);}},10000);
  const invitation=location.hash.slice(1);if(invitation){history.replaceState(null,'','/creator');safe(()=>unlock(invitation))();}
})();
