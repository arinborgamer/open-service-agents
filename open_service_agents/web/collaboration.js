/* Operator controls for scoped invitations, creator conversations and explicit availability decisions. */
(() => {
  const replyDrafts=new Map();
  window.addEventListener('beforeunload',event=>{if(replyDrafts.size){event.preventDefault();event.returnValue='';}});
  titles.requests='Needs your attention';
  const requests=el('section',undefined,'view');requests.id='view-requests';requests.hidden=true;
  requests.innerHTML='<div class="section-heading"><div><span class="eyebrow">KEEP COLLABORATIONS MOVING</span><h2>One answer at a time.</h2></div><button id="refresh-creator-requests" class="secondary">Refresh requests</button></div><div class="request-grid"><section class="panel"><h3>Meeting requests</h3><div id="pending-meetings"></div></section><section class="panel"><h3>Needs your answer</h3><div id="pending-answers"></div></section></div>';
  $('#workspace').append(requests);
  const shortcut=action('Creator requests',()=>view('requests'),'tool-launcher');shortcut.append(el('span','Messages and meetings waiting for you.'));$('#studio-more-menu')?.prepend(shortcut);
  const homeCard=el('section',undefined,'panel collaboration-attention');homeCard.hidden=true;
  $('#view-home .focus-paths')?.before(homeCard);
  function creatorName(id){return creatorProjects.find(p=>p.id===id)?.name||'Creator';}
  async function loadRequests(){
    const data=await api('/v1/collaboration'),meetings=$('#pending-meetings'),answers=$('#pending-answers');meetings.replaceChildren();answers.replaceChildren();
    for(const m of data.meetings){const item=el('article',undefined,'request-card');item.append(el('span','Awaiting your availability','tag'),el('h4',creatorName(m.project_id)+' · '+m.topic),el('p',m.preferences+' · '+m.timezone),action('Review request',()=>meetingDialog(m)));meetings.append(item);}
    for(const m of data.needs_answer){const item=el('article',undefined,'request-card');item.append(el('h4',creatorName(m.project_id)),el('p',m.body),action('Answer in workspace',async()=>{await openCreator(m.project_id);view('creators');$('#creator-collaboration')?.scrollIntoView({block:'start'});}));answers.append(item);}
    if(!data.meetings.length)meetings.append(el('p','No meetings waiting.','empty'));if(!data.needs_answer.length)answers.append(el('p','You’re caught up.','empty'));
    homeCard.replaceChildren();homeCard.hidden=!(data.meetings.length||data.needs_answer.length);
    if(!homeCard.hidden){const text=el('div');text.append(el('span','YOUR COLLABORATORS','eyebrow'),el('h3',data.meetings.length+' meeting requests · '+data.needs_answer.length+' questions'),el('p','They’re waiting for your input.'));homeCard.append(text,action('Review requests →',()=>view('requests')));}
  }
  const previousRefresh=refresh;refresh=async()=>{await previousRefresh();await loadRequests();};
  $('#refresh-creator-requests').addEventListener('click',safe(loadRequests));
  async function meetingDialog(m){
    const d=modal('Check your availability');d.classList.add('meeting-dialog');
    d.append(el('h3',creatorName(m.project_id)+' · '+m.topic),el('p',m.preferences+' · '+m.timezone));
    const form=el('form');form.append(creatorField('Start time (your browser timezone)','starts','','datetime-local'),
      creatorSelect('Length','minutes',[[15,'15 minutes'],[30,'30 minutes'],[45,'45 minutes'],[60,'60 minutes']].map(([n,s])=>[String(n),s]),'30'),
      creatorField('Meeting link or location','location','','text',true,1000),optionalNote('Message to the creator','response','',1000));
    const check=el('label',undefined,'check'),input=el('input');input.type='checkbox';input.name='checked';input.required=true;check.append(input,el('span','I checked my availability and can attend this slot.'));form.append(check,
      el('p','Times are entered in '+Intl.DateTimeFormat().resolvedOptions().timeZone+'. Confirmation appears in the workspace. Calendar invitations are not sent.','compact-note'));
    const submit=el('button','Confirm meeting');submit.type='submit';form.append(submit);
    form.elements.starts.addEventListener('input',()=>{input.checked=false;});
    form.addEventListener('submit',safe(async()=>{const start=new Date(form.elements.starts.value);if(Number.isNaN(start.getTime()))throw Error('Choose a valid start time.');await api('/v1/collaboration/meeting',{id:m.id,version:m.version,state:'confirmed',starts:start.toISOString(),ends:new Date(start.getTime()+Number(form.elements.minutes.value)*60000).toISOString(),location:form.elements.location.value,response:form.elements.response.value,availability_checked:input.checked});d.close();await loadRequests();if(currentProject?.id===m.project_id)await renderCollaboration(currentProject);notice('Meeting confirmed in the creator workspace.');}));
    d.append(form,action('Decline request',async()=>{await api('/v1/collaboration/meeting',{id:m.id,version:m.version,state:'declined',response:form.elements.response.value});d.close();await loadRequests();if(currentProject?.id===m.project_id)await renderCollaboration(currentProject);notice('Meeting declined. The creator can see your response.');}));
  }
  async function inviteDialog(p){
    const d=modal('Invite '+p.name);d.append(el('p','A private link lets this creator add material, edit their product and talk with you. Creating a new link replaces the old one.'));
    const controls=el('div',undefined,'actions');controls.append(action('Create 14-day creator link',async()=>{
      assertCreatorSaved();assertSourceSaved();
      const result=await api('/v1/collaboration/invite',{project_id:p.id,version:p.version});
      controls.replaceChildren();const url=location.origin+result.path;
      const field=creatorField('Private link (shown once)','private_link',url,'password',false,4096);field.querySelector('input').readOnly=true;d.append(field);
      const share=el('div',undefined,'actions');share.append(action('Copy private link',async()=>{await navigator.clipboard.writeText(url);notice('Private invitation copied. Share it only with this creator.');}),action('Open creator workspace',()=>window.open(url,'_blank','noopener,noreferrer')));d.append(share,
        el('p','Expires '+new Date(result.expires*1000).toLocaleString()+'. Keep the original link; reloading the creator tab requires it.','compact-note'));
      if(location.hostname==='localhost'||location.hostname==='127.0.0.1')d.append(el('p','This address works on this computer. A public HTTPS deployment is needed before a remote creator can open it.','connection-warning'));
    }));d.append(controls);
  }
  async function renderCollaboration(p){
    let root=$('#creator-collaboration');if(!root){root=el('section',undefined,'panel creator-collaboration');root.id='creator-collaboration';$('#creator-detail').append(root);}
    const ticket=p.id;const data=await api('/v1/collaboration/'+ticket);if(currentProject?.id!==ticket||!root.isConnected)return;
    root.replaceChildren();const heading=el('div',undefined,'section-heading');heading.append(el('div'));heading.firstChild.append(el('span','MADE TOGETHER','eyebrow'),el('h3','Their workspace. Your decisions.'));
    const controls=el('div',undefined,'actions');controls.append(action(data.access_expires>Date.now()/1000?'Replace creator link':'Invite creator',()=>inviteDialog(p)));
    if(data.access_expires>Date.now()/1000)controls.append(action('Revoke access',async()=>{const d=modal('Revoke creator access?');d.append(el('p','The current private link will stop working. Saved material and editions remain.'),action('Revoke link',async()=>{await api('/v1/collaboration/revoke',{project_id:p.id,version:p.version});d.close();await renderCollaboration(p);notice('Creator access revoked.');}));}));heading.append(controls);root.append(heading);
    const grid=el('div',undefined,'request-grid'),conversation=el('section'),meetings=el('section');grid.append(conversation,meetings);root.append(grid);
    conversation.append(el('h4','Conversation'));const log=el('div',undefined,'owner-message-list');log.tabIndex=0;log.setAttribute('role','log');log.setAttribute('aria-label','Creator conversation');
    for(const m of data.messages){const item=el('article',undefined,'owner-message owner-message-'+m.actor);item.append(el('small',m.actor==='creator'?p.name:m.actor==='operator'?'You':'Automated assistant'),el('p',m.body));if(m.needs_owner)item.append(el('span','Needs your answer','tag'));log.append(item);}
    if(!data.messages.length)log.append(el('p','Creator questions will appear here.','empty'));conversation.append(log);
    const draft=replyDrafts.get(p.id),form=el('form');form.id='operator-reply-form';form.append(optionalNote('Your reply','body',draft?.body||'',3000));form.elements.body.required=true;
    const waiting=data.messages.filter(m=>m.needs_owner);const choices=creatorSelect('Reply to','reply_to',[['','General message'],...waiting.map(m=>[m.id,m.body.slice(0,85)])],draft?.reply_to??waiting[0]?.id??'');form.append(choices);
    const remember=()=>{const body=form.elements.body.value,reply_to=form.elements.reply_to.value,old=replyDrafts.get(p.id);if(body){const same=old?.body===body&&old?.reply_to===reply_to;replyDrafts.set(p.id,{body,reply_to,key:same?old.key:crypto.randomUUID(),pending:same?old.pending:false});}else replyDrafts.delete(p.id);};form.addEventListener('input',remember);form.addEventListener('change',remember);
    const send=el('button','Send in workspace');send.type='submit';form.append(send);
    form.inert=!!draft?.pending;
    form.addEventListener('submit',safe(async()=>{if(replyDrafts.get(p.id)?.pending)throw Error('This reply is still being saved.');remember();const submitted=replyDrafts.get(p.id);submitted.pending=true;form.inert=true;try{await api('/v1/collaboration/message',{project_id:p.id,body:submitted.body,reply_to:submitted.reply_to,request_key:submitted.key});if(replyDrafts.get(p.id)?.key===submitted.key){replyDrafts.delete(p.id);form.elements.body.value='';}await loadRequests();notice('Reply saved in the creator workspace.');}finally{if(replyDrafts.get(p.id)?.key===submitted.key)submitted.pending=false;form.inert=false;if(currentProject?.id===p.id)await renderCollaboration(currentProject);}}));conversation.append(form,
      action('Discard reply draft',()=>{if(replyDrafts.get(p.id)?.pending)throw Error('Wait for the pending reply to finish.');replyDrafts.delete(p.id);form.elements.body.value='';notice('Reply draft discarded.');}));
    for(const task of data.assistant.filter(t=>t.state==='draft')){const suggestion=el('details');suggestion.append(el('summary','Review assistant reply draft'),el('p',task.result.reply),action('Use draft in reply',()=>{if(form.elements.body.value&&!window.confirm('Replace your unsent reply with this assistant draft?'))return;form.elements.body.value=task.result.reply;form.elements.reply_to.value=task.message_id;remember();form.elements.body.focus();}));conversation.append(suggestion);}
    for(const task of data.assistant.filter(t=>t.state==='failed'))conversation.append(el('p',task.error,'compact-note'),action('Retry assistant reply',async()=>{await api('/v1/collaboration/retry',{id:task.id});await renderCollaboration(p);notice('Assistant reply queued.');}));
    meetings.append(el('h4','Meetings'));
    for(const m of data.meetings){const item=el('article',undefined,'request-card');item.append(el('span',m.state==='requested'?'Awaiting your availability':m.state,'tag'),el('h4',m.topic),el('p',m.preferences+' · '+m.timezone));
      if(m.starts)item.append(el('p',new Date(m.starts).toLocaleString()+' – '+new Date(m.ends).toLocaleTimeString()));
      if(m.state==='requested')item.append(action('Check availability',()=>meetingDialog(m)));
      if(m.state==='confirmed')item.append(action('Cancel meeting',async()=>{const d=modal('Cancel this meeting?');const note=optionalNote('Message to the creator','response','',1000);d.append(note,action('Cancel meeting',async()=>{await api('/v1/collaboration/meeting',{id:m.id,version:m.version,state:'cancelled',response:note.querySelector('textarea').value});d.close();await renderCollaboration(p);await loadRequests();notice('Meeting cancelled in the workspace.');}));}));meetings.append(item);}
    if(!data.meetings.length)meetings.append(el('p','No meeting requested.','empty'));
  }
  document.addEventListener('studio:creator-editor',()=>{if(currentProject)renderCollaboration(currentProject).catch(e=>notice(e.message,true));});
  const previousShowJob=showJob;
  showJob=async id=>{
    const opening = previousShowJob(id);
    const selection = jobSelection;
    const job = await opening;
    if (!job || selection !== jobSelection || job.state !== 'ready') return;
    const state = await api('/v1/artwork');
    if (selection !== jobSelection) return;
    const details=el('details',undefined,'artwork-options');details.append(el('summary','Cover illustration'));
    const tasks=state.tasks.filter(t=>t.job_id===id),latest=tasks[0];
    if(latest)details.append(el('p','Artwork: '+latest.state+(latest.error?' · '+latest.error:''),'compact-note'));
    if(state.cloudflare_budget){const budget=state.cloudflare_budget;details.append(el('p',
      (budget.paused?'Cloudflare requests paused. ':'')+'Image requests today: '+budget.attempts_today+'/'+budget.daily_attempt_limit+'. Identical completed illustrations are reused.','compact-note'));}
    if(job.locked){details.append(el('p','Create an editable edition to change this cover.','compact-note'));}
    else if(!state.configured){details.append(el('p','Connect artwork with Set Up Artwork.cmd or Set Up Gemini.cmd. Gemini images require separate paid-usage approval.','compact-note'));}
    else {
      const form=el('form');const providers=state.providers.filter(provider=>provider.configured);
      form.append(creatorSelect('Image provider','provider',providers.map(provider=>[provider.id,provider.name]),providers.find(provider=>provider.id===state.primary_provider)?.id||providers[0].id),optionalNote('Describe the illustration','prompt',selectedJob.brief.creative_brief?.visual_direction||'',1500));form.elements.prompt.required=true;
      const check=el('label',undefined,'check'),input=el('input');input.type='checkbox';input.required=true;check.append(input,el('span','I reviewed the art direction and understand this uses my provider quota.'));form.append(check,el('p','Illustration only; titles remain editable. Review provider billing before generating. Approved editions must be copied before changing artwork.','compact-note'));
      const generate=el('button','Generate cover illustration');generate.type='submit';form.append(generate);
      form.addEventListener('submit',safe(async()=>{await api('/v1/artwork',{job_id:id,provider:form.elements.provider.value,prompt:form.elements.prompt.value,reviewed:input.checked});await showJob(id);notice('Artwork queued. Refresh this draft to check the result.');}));details.append(form);
    }
    $('#job-detail').append(details);
  };
})();
