// Creator workspace. Source text is data and is rendered only through textContent/value.
let creatorProjects = [], currentProject = null;
let fullAutoControlsLoaded=false, fullAutoDirty=false, fullAutoFeedLoaded=false;
const seenFullAutoEvents=new Set();
const fullAutoEventKey=item=>item.id||`${item.created}:${item.kind}:${item.message}`;
const creatorStages = {
  shortlist:'Shortlist', ready_to_pitch:'Ready to pitch', contacted:'Contacted', discussion:'In discussion', agreed:'Agreement recorded',
  production:'In production', review:'Creator review', launched:'Launch recorded', declined:'Declined', 'opt-out':'Do not contact'
};
const productThemeNames={ocean:'Ocean blue',forest:'Forest green',clay:'Warm terracotta',violet:'Orchid violet',amber:'Golden amber',slate:'Slate blue'};
const productThemeCss=el('link');productThemeCss.rel='stylesheet';productThemeCss.href='/product-themes.css';document.head.append(productThemeCss);
titles.creators = 'Creator workspace';
titles.setup = 'Launch checklist';
for (const name of ['creators','setup']) {
  const button = el('button', titles[name]);
  button.dataset.view = name;
  if (name === 'creators') $('#navigation').prepend(button); else $('#navigation').append(button);
}

const creatorView = el('section', undefined, 'view');
creatorView.id = 'view-creators';
creatorView.innerHTML = `
  <section class="creator-hero">
    <div><span class="eyebrow">FROM THEIR EXPERTISE. TO SOMETHING USEFUL.</span>
      <h2>A place for every<br>creator collaboration.</h2>
      <p>Find the fit. Agree on the work. Shape a product together.</p>
      <div class="actions"><button id="add-creator-project" type="button">New collaboration <span aria-hidden="true">↗</span></button>
        <button id="open-launch-checklist" class="secondary" type="button">Launch checklist</button></div></div>
    <div class="product-stack" aria-label="Product pack includes a guide, a workbook and an editable mind map">
      <div class="stack-sheet sheet-back"><span>MIND MAP</span><div class="map-symbol" aria-hidden="true">┬<br>├──<br>└──</div><small>See the connections.</small></div>
      <div class="stack-sheet sheet-middle"><span>WORKBOOK</span><strong>Put it<br>into practice.</strong><small>Notes · exercises · next steps</small></div>
      <div class="stack-sheet sheet-front"><span>THE CREATOR EDITION</span><strong>Know-how,<br>made useful.</strong><div class="book-rule"></div><small>Guide + workbook + chapter map</small></div>
    </div>
  </section>
  <section class="panel full-auto-pilot" aria-labelledby="full-auto-title">
    <div class="section-heading"><div><span class="eyebrow">OPTIONAL · DRAFTS ONLY</span><h2 id="full-auto-title">Full-Auto Pilot</h2><p class="compact-note">Find public creator profiles, review accessible Reels, and prepare unsent pitch drafts. Creator permission is still required before making their product.</p></div><span id="full-auto-status" class="tag">Stopped</span></div>
    <div class="creator-filters"><label>Broad niche seed (optional)<input id="full-auto-seed" maxlength="120" placeholder="Leave blank for automatic niche rotation"></label>
      <label>Cycle cap<input id="full-auto-cycle-cap" type="number" min="1" max="5" value="5"></label>
      <label>Daily cap<input id="full-auto-daily-cap" type="number" min="1" max="15" value="15"></label></div>
    <label id="full-auto-opt-in-label" class="check"><input id="full-auto-opt-in" type="checkbox">I understand sampled public video frames may be sent to Gemini Free Tier. No audio is sent; provider quotas and retention rules still apply.</label>
    <div class="actions"><button id="full-auto-toggle" type="button">Start Full-Auto</button><span id="full-auto-count" class="compact-note">0 / 15 creators today</span></div>
    <div class="columns"><section><h3>Activity</h3><div id="full-auto-feed" class="stack" aria-live="polite"></div></section><section><h3>Ready to Pitch</h3><div id="full-auto-queue" class="stack"></div></section></div>
  </section>
  <div id="creator-summary" class="creator-summary" aria-live="polite"></div>
  <section class="panel creator-pipeline"><div class="section-heading"><div><h2>Your collaborations</h2><p class="compact-note">Stages reflect your records. An interested reply is not a signed agreement.</p></div><span class="tag">Private workspace</span></div>
    <div class="creator-filters"><label>Find a collaboration<input id="creator-search" type="search" placeholder="Creator, product or next action"></label>
      <label>Stage<select id="creator-stage-filter"><option value="">All stages</option></select></label></div>
    <div id="creator-board" class="creator-board"></div>
  </section>
  <section id="creator-detail" class="panel creator-detail" hidden></section>`;
$('#workspace').prepend(creatorView);
const setupView = el('section', undefined, 'view');
setupView.id = 'view-setup'; setupView.hidden = true;
setupView.append(el('h2','Three connections. One step at a time.'),
  el('p','You can add creators and work on permitted material now.'));
const ownerSteps=el('ol',undefined,'owner-steps');ownerSteps.id='owner-steps';setupView.append(ownerSteps);
const hostingNote=el('p',undefined,'compact-note');hostingNote.id='hosting-note';setupView.append(hostingNote);
const beforeSales=el('details',undefined,'help-details');beforeSales.append(el('summary','Before your first sale'),
  el('p','Your parent confirms the seller details, creator agreement, refund and privacy policies, and tax treatment. A bank connection alone does not finish those steps.'),
  el('p','Then verify one real product, checkout, delivery and refund before enabling live payments or messages.'));
setupView.append(beforeSales);
const runtimeDetails=el('details',undefined,'help-details');runtimeDetails.append(el('summary','Tools and running status'));
const readinessGrid = el('div', undefined, 'readiness-grid');runtimeDetails.append(readinessGrid);setupView.append(runtimeDetails);
$('#workspace').append(setupView);
for (const [value,label] of Object.entries(creatorStages)) {
  const option = el('option',label); option.value=value; $('#creator-stage-filter').append(option);
}

function creatorSelect(label, name, options, value) {
  const wrap = el('label',label), select = el('select'); select.name=name;
  populateSelect(select,options); select.value=value; wrap.append(select); return wrap;
}
function productDesignFields(form,initial={}) {
  const details=el('details',undefined,'help-details form-options product-design-options');details.append(el('summary','Look & colours'));
  const row=el('div',undefined,'form-row');
  row.append(creatorSelect('Colour palette','design_palette',[['auto','Choose for this creator'],...Object.entries(productThemeNames)],initial.palette||'auto'),
    creatorSelect('Reading layout','design_layout',[['creator','Creator guide'],['editorial','Editorial guide'],['field-notes','Field notes'],['studio','Visual studio'],['workshop','Practice workbook']],initial.layout||'creator'));
  const preview=el('div',undefined,'design-preview theme-ocean layout-editorial');preview.setAttribute('aria-label','Product design preview');
  const heading=el('div','Your creator edition','design-preview-header'),body=el('div',undefined,'design-preview-body'),caption=el('small');
  body.append(el('p','One section. One useful next step.'),caption);preview.append(heading,body);details.append(row,
    creatorField('Custom brand colour (optional)','design_accent',initial.accent||'','text',false,7),
    creatorField('Cover credit','design_creator_label',initial.creator_label||'','text',false,150),
    preview,el('p','Use a dark six-digit hex colour for readable white cover text. Design changes apply to the next edition.','compact-note'));
  let sequence=0;
  async function render(){
    const ticket=++sequence;
    const paletteInput=row.querySelector('[name=design_palette]'),layout=row.querySelector('[name=design_layout]').value;
    const title=form.elements.product_title?.value||form.elements.topic?.value||'Your creator edition';
    let palette=paletteInput.value,automatic=false;
    if(palette==='auto'){
      automatic=true;palette='ocean';
      const seed=(form.elements.profile_url?.value||(form.id==='brief-form'?includedLeads[0]?.profile_url:'')||form.elements.topic?.value||'').trim();
      if(seed&&globalThis.crypto?.subtle){const bytes=new Uint8Array(await crypto.subtle.digest('SHA-256',new TextEncoder().encode(seed)));const index=(((bytes[0]*16777216)+(bytes[1]*65536)+(bytes[2]*256)+bytes[3])%Object.keys(productThemeNames).length);palette=Object.keys(productThemeNames)[index];}
    }
    if(ticket!==sequence)return;
    preview.className='design-preview theme-'+palette+' layout-'+layout;heading.textContent=title;
    caption.textContent=(automatic?'Suggested · ':'')+productThemeNames[palette]+' / '+({creator:'Creator guide','editorial':'Editorial guide','field-notes':'Field notes',studio:'Visual studio',workshop:'Practice workbook'}[layout]);
    const accent=form.elements.design_accent?.value;
    heading.style.backgroundColor=/^#[0-9a-fA-F]{6}$/.test(accent)?accent:'';
  }
  const update=()=>render().catch(()=>{caption.textContent='Choose a palette to preview its colours.';});
  form.addEventListener('input',event=>{if(['design_palette','design_layout','design_accent','profile_url','product_title','topic'].includes(event.target.name))update();});
  form.addEventListener('change',event=>{if(event.target.closest('.product-design-options'))update();});
  if(form.id==='brief-form')document.addEventListener('studio:brief-context',update);
  queueMicrotask(update);
  return details;
}
function creatorField(label,name,value='',type='text',required=true,max=300) {
  const wrap=field(label,name,value,type), input=wrap.querySelector('input,textarea');
  input.required=required; input.maxLength=max; return wrap;
}
function optionalNote(label,name,value='',max=2000) { return creatorField(label,name,value,'textarea',false,max); }

function creativeDirectionFields(initial={}) {
  const details=el('details',undefined,'help-details form-options creator-direction');details.append(el('summary','Creator voice & teaching direction'));
  for(const [name,label] of [['voice','How should it sound?'],['outcome','What should the reader accomplish?'],['signature','Creator’s signature method'],['visual_direction','Visual direction'],['avoid','What should we avoid?']])
    details.append(optionalNote(label,'direction_'+name,initial[name]||'',800));
  return details;
}

function renderCreatorBoard() {
  const query=$('#creator-search').value.trim().toLowerCase(), stage=$('#creator-stage-filter').value;
  const records=creatorProjects.filter(p=>(!stage||p.status===stage)&&[p.name,p.product_title,p.next_action].join(' ').toLowerCase().includes(query));
  const groups=[['Making connections',['shortlist','contacted']],['Ready to pitch',['ready_to_pitch']],['Finding the fit',['discussion','agreed']],
    ['Making the product',['production','review']],['Outcomes',['launched','declined','opt-out']]];
  const board=$('#creator-board'); board.replaceChildren();
  for (const [title,stages] of groups) {
    const column=el('section',undefined,'pipeline-column'), rows=records.filter(p=>stages.includes(p.status));
    const heading=el('div',undefined,'pipeline-heading'); heading.append(el('h3',title),el('span',String(rows.length),'column-count')); column.append(heading);
    for(const p of rows) {
      const card=el('button',undefined,'creator-card'); card.type='button';
      card.append(el('span',creatorStages[p.status],'stage-pill stage-'+p.status),el('strong',p.name),el('span',p.product_title,'creator-product'),
        el('small',p.next_action||'Add a next action'),el('span',p.source_count+' sources · '+(p.creator_share_bps/100)+'% creator','creator-meta'));
      card.addEventListener('click',safe(()=>openCreator(p.id))); column.append(card);
    }
    if(!rows.length)column.append(el('p',query||stage?'No matches in this stage.':'Your next collaboration starts here.','pipeline-empty'));
    board.append(column);
  }
  const summary=$('#creator-summary'); summary.replaceChildren();
  const metrics=[['Collaborations',creatorProjects.length],['In discussion',creatorProjects.filter(p=>p.status==='discussion').length],
    ['Making products',creatorProjects.filter(p=>['production','review'].includes(p.status)).length],
    ['Launches recorded',creatorProjects.filter(p=>p.status==='launched').length]];
  for(const [label,value] of metrics){const item=el('div');item.append(el('strong',String(value)),el('span',label));summary.append(item);}
}

async function loadCreatorProjects() {
  creatorProjects=await api('/v1/creator-projects'); renderCreatorBoard();
}
async function loadFullAuto() {
  const data=await api('/v1/full-auto');
  $('#full-auto-status').textContent=data.stopping?'Stopping':data.running?'Running':data.paused_reason||'Stopped';
  $('#full-auto-toggle').textContent=data.running?'Stop':'Start Full-Auto';
  if(!fullAutoControlsLoaded||!fullAutoDirty){
    $('#full-auto-seed').value=data.seed||'';$('#full-auto-cycle-cap').value=data.cycle_cap||5;$('#full-auto-daily-cap').value=data.daily_cap||15;
    $('#full-auto-opt-in').checked=!!data.opted_in;fullAutoControlsLoaded=true;
  }
  $('#full-auto-opt-in').disabled=!!data.opted_in;
  $('#full-auto-opt-in-label').classList.toggle('saved',!!data.opted_in);
  $('#full-auto-count').textContent=`${data.today_count} / ${data.daily_cap} creators today`;
  const feed=$('#full-auto-feed');
  if(!fullAutoFeedLoaded){
    feed.setAttribute('aria-live','off');feed.replaceChildren();
    if(!data.events.length)feed.append(el('p','No pilot activity yet.','empty'));
    for(const item of [...data.events].slice(0,12).reverse()){feed.prepend(el('p',new Date(item.created*1000).toLocaleTimeString()+' · '+item.message,'compact-note'));seenFullAutoEvents.add(fullAutoEventKey(item));}
    fullAutoFeedLoaded=true;queueMicrotask(()=>feed.setAttribute('aria-live','polite'));
  }else{
    for(const item of [...data.events].slice(0,12).reverse())if(!seenFullAutoEvents.has(fullAutoEventKey(item))){
      feed.querySelector('.empty')?.remove();feed.prepend(el('p',new Date(item.created*1000).toLocaleTimeString()+' · '+item.message,'compact-note'));seenFullAutoEvents.add(fullAutoEventKey(item));
    }
    while(feed.children.length>12)feed.lastElementChild.remove();
  }
  const queue=$('#full-auto-queue');queue.replaceChildren();
  if(!data.queue.length)queue.append(el('p','Unsent pitch drafts awaiting your review will appear here.','empty'));
  for(const item of data.queue){
    const card=el('article',undefined,'card');card.append(el('span',item.score+'/100 · '+item.name,'tag'),el('h4',item.product_title),el('p',item.rationale,'compact-note'));
    card.append(action('Copy pitch',async()=>{await navigator.clipboard.writeText(item.pitch_draft);notice('Unsent pitch draft copied.');}),action('View product brief',()=>openCreator(item.id)));
    queue.append(card);
  }
}
async function loadReadiness() {
  const data=await api('/v1/readiness'); readinessGrid.replaceChildren();ownerSteps.replaceChildren();
  const accountLinks={payments:['Open Whop','https://whop.com/dashboard/'],email:['Mailbox setup','https://github.com/arinborgamer/open-service-agents/blob/main/docs/OUTLOOK.md'],instagram:['Instagram API guide','https://developers.facebook.com/documentation/instagram-platform/instagram-api-with-instagram-login']};
  for(const [index,step] of (data.owner_steps||[]).entries()){
    const item=el('li',undefined,'panel owner-step'),heading=el('div',undefined,'section-heading');
    heading.append(el('h3',(index+1)+'. '+step.name),el('span',step.state,'tag'));item.append(heading,el('p',step.detail));
    const help=el('details',undefined,'help-details');help.append(el('summary','How to connect'),el('p',step.help));
    const instructions={payments:'Set Up Payments.cmd checks WHOP_API_KEY and WHOP_ACCOUNT_ID in the ignored root .env without editing it. Configure the Whop webhook secret separately, then verify a test event and a real end-to-end checkout before enabling live collection.',email:'For personal Outlook, use the browser sign-in instructions below. For a supported SMTP mailbox, configure sender, server and authentication privately. Verify one authorized test message before enabling sending.',instagram:'Choose the account identity with your parent. The supported Meta API route uses a professional account. This app currently accepts supplied transcripts and permitted material; it does not yet have a Meta OAuth connection button.'};
    help.append(el('p',instructions[step.id]));const [label,url]=accountLinks[step.id];const link=el('a',label);link.href=url;link.target='_blank';link.rel='noreferrer';help.append(link);item.append(help);ownerSteps.append(item);
  }
  hostingNote.textContent=data.https_address_configured?'An HTTPS address is configured. Reachability, checkout and webhooks still need verification.':'Running on this computer. Keep it awake for background work; public checkout still needs server hosting.';
  for(const check of data.checks){const card=el('section',undefined,'panel readiness-card');card.append(el('span',check.state.replaceAll('-',' '),'tag'),el('h3',check.name),el('p',check.detail));readinessGrid.append(card);}
}
const refreshBeforeCreatorWorkspace=refresh;
refresh=async()=>{await refreshBeforeCreatorWorkspace();await Promise.all([loadCreatorProjects(),loadReadiness(),loadFullAuto()]);};
$('#creator-search').addEventListener('input',renderCreatorBoard);
$('#creator-stage-filter').addEventListener('change',renderCreatorBoard);
$('#add-creator-project').addEventListener('click',safe(()=>openCreator()));
$('#open-launch-checklist').addEventListener('click',()=>view('setup'));
$('#full-auto-toggle').addEventListener('click',safe(async()=>{
  if($('#full-auto-toggle').textContent==='Stop')await api('/v1/full-auto/stop',{});
  else await api('/v1/full-auto/start',{seed:$('#full-auto-seed').value.trim(),cycle_cap:Number($('#full-auto-cycle-cap').value),daily_cap:Number($('#full-auto-daily-cap').value),gemini_free_tier_opt_in:$('#full-auto-opt-in').checked});
  fullAutoDirty=false;fullAutoControlsLoaded=false;await loadFullAuto();
}));
for(const id of ['full-auto-seed','full-auto-cycle-cap','full-auto-daily-cap','full-auto-opt-in'])$('#'+id).addEventListener('input',()=>{fullAutoDirty=true;});
setInterval(()=>{if(token&&!creatorView.hidden&&!document.hidden)loadFullAuto().catch(error=>notice(error.message,true));},5000);

let creatorSelection = 0;
let creatorSaving = false;

function saveInCreatorWorkspace(operation) {
  return async () => {
    if (creatorSaving) throw Error('Wait for the current save to finish.');
    creatorSaving = true;
    creatorSelection++;
    creatorView.inert = true;
    creatorView.setAttribute('aria-busy', 'true');
    try {
      await operation();
    } finally {
      creatorSaving = false;
      creatorView.inert = false;
      creatorView.removeAttribute('aria-busy');
    }
  };
}

async function openCreator(id, options={}) {
  if (creatorSaving && !options.afterSave) throw Error('Wait for the current save to finish.');
  const selection = ++creatorSelection;
  assertCreatorSaved();
  if(!options.sourceDraft)assertSourceSaved();
  const incoming = id ? await api('/v1/creator-projects/'+id) : null;
  if (selection !== creatorSelection) return;
  assertCreatorSaved();
  if (!options.sourceDraft) assertSourceSaved();
  currentProject = incoming;
  const p=currentProject, area=$('#creator-detail'); area.hidden=false; area.replaceChildren();
  const heading=el('div',undefined,'section-heading');heading.append(el('h2',p?p.name:'Start a collaboration'),action('Close',()=>{assertCreatorSaved();assertSourceSaved();creatorSelection++;area.hidden=true;currentProject=null;}),action('Discard unsaved edits',()=>{
    const dialog=modal('Discard unsaved collaboration and source edits?');
    dialog.append(el('p','Saved records stay in your workspace. Only the changes in these forms will be discarded.'),action('Discard edits',()=>{dialog.close();creatorSelection++;area.hidden=true;area.replaceChildren();currentProject=null;notice('Unsaved edits discarded.');}));
  }));area.append(heading);
  const grid=el('div',undefined,'creator-editor-grid'), form=el('form');form.id='creator-project-form';
  form.append(creatorField('Creator name','name',p?.name||'', 'text',true,150),
    creatorField('Creator profile URL','profile_url',p?.profile_url||'', 'url',true,2048),
    creatorField('Product working title','product_title',p?.product_title||''),
    creatorField('Who is this for?','audience',p?.audience||'','text',true,500),
    creatorField('What problem will it solve?','problem',p?.problem||'','textarea',true,1000));
  const formatRow=el('div',undefined,'form-row');
  formatRow.append(creatorSelect('Product format','format',[['ebook','Ebook'],['workbook','Workbook'],['course','Written course'],['coaching','Coaching plan']],p?.format||'ebook'),
    creatorField('Chapters','chapter_count',p?.chapter_count||3,'number'));form.append(formatRow);
  form.elements.chapter_count.min=3; form.elements.chapter_count.max=12;
  form.append(productDesignFields(form,p?(p.design||{palette:'auto',layout:'editorial'}):{}));
  form.append(creativeDirectionFields(p?.creative_brief||{}));
  form.append(creatorSelect('Collaboration stage','status',Object.entries(creatorStages),p?.status||'shortlist'));
  const share=creatorField('Proposed creator affiliate commission (%)','share',p?p.creator_share_bps/100:60,'number');
  share.querySelector('input').min=0;share.querySelector('input').max=100;share.querySelector('input').step='.01';form.append(share,
    el('p','No upfront creator fee. The proposed 60% is a Whop affiliate commission on eligible sales attributed to the creator’s affiliate code. Confirm enrollment, attribution and terms with each creator; it is not a guaranteed net split on every order.','compact-note'),
    creatorField('Creator’s Whop affiliate code','whop_affiliate_code',p?.whop_affiliate_code||'','text',false,100),
    el('p','A verified affiliate code is required to attribute checkout to this creator. Do not guess it from their social handle.','compact-note'),
    creatorField('Next action','next_action',p?.next_action||'','text',false,500),
    optionalNote('Agreement reference & responsibilities','agreement_notes',p?.agreement_notes||'',3000),
    optionalNote('Creator’s final approval reference','approval_notes',p?.approval_notes||''),
    optionalNote('Private collaboration notes','notes',p?.notes||'',3000));
  const controls=el('div',undefined,'actions'), save=el('button','Save collaboration');save.type='submit';controls.append(save);form.append(controls);
  form.addEventListener('submit',safe(saveInCreatorWorkspace(async()=>{
    const sourceForm = $('#creator-source-form');
    const sourceDraft = sourceForm ? Object.fromEntries(new FormData(sourceForm)) : null;
    if (['review','launched'].includes(form.elements.status.value)) assertSourceSaved();
    const saved = await saveCreatorForm(form,p);
    await loadCreatorProjects();
    await openCreator(saved.id,{sourceDraft, afterSave:true});
    notice('Collaboration saved.');
  })));
  grid.append(form);
  const side=el('div',undefined,'creator-materials');grid.append(side);area.append(grid);
  if(!p){side.append(el('h3','Start with the reader.'),el('p','Save a specific product idea, then add permitted captions, notes or transcripts.'),el('p','You can research the fit before an agreement. Production requires an agreement reference and sources you can adapt.','compact-note'));}
  else {
    side.append(el('h3','Creator materials'),el('p','Paste the useful content. A Reel link alone does not provide its video or audio.','compact-note'));
    if(p.full_auto){
      const proposal=el('section',undefined,'panel full-auto-proposal');
      proposal.append(el('h3','Full-Auto research concept'),el('span',p.full_auto.score+'/100 provisional fit','tag'));
      if(p.full_auto.review_status==='quota_paused')proposal.append(el('span','Quota paused · manual follow-up','tag'));
      proposal.append(
        el('p',p.full_auto.rationale,'compact-note'),el('pre',p.full_auto.product_brief),
        el('p','Public-reference research only. This concept and pitch are drafts; ask the creator for permission and confirm the audience need before building anything.','compact-note'));
      if(p.full_auto.visual_observation)proposal.append(el('blockquote',p.full_auto.visual_observation));
      if(p.full_auto.review_observations){
        const review=el('details',undefined,'source-card'),timestamps=p.full_auto.review_timestamps||[];
        review.append(el('summary','Timestamped Reel observations · '+timestamps.length+' frames'));
        if(timestamps.length)review.append(el('p',timestamps.map(seconds=>{const value=Math.max(0,Math.floor(seconds));return Math.floor(value/60)+':'+String(value%60).padStart(2,'0');}).join(' · '),'compact-note'));
        review.append(el('pre',p.full_auto.review_observations),el('p',[p.full_auto.review_provider,p.full_auto.review_model].filter(Boolean).join(' · ')+' · visual only, no audio','compact-note'));
        proposal.append(review);
      }
      if(p.full_auto.pitch_draft)proposal.append(el('h4','Unsent pitch draft'),el('pre',p.full_auto.pitch_draft));
      if(p.full_auto.reviewed_reel)proposal.append(sourceLink(p.full_auto.reviewed_reel));
      side.append(proposal);
    }
    const visualReviews=p.visual_reviews||[];
    if(visualReviews.length){
      const insights=el('section',undefined,'panel approved-visual-insights');
      insights.append(el('h3','Approved Reel visual insights'),el('p','Visual evidence only · no audio or transcript. Review these observations before creating the product brief.','compact-note'));
      for(const review of visualReviews){
        const item=el('details',undefined,'source-card');
        item.append(el('summary',review.title||'Approved Reel review'),sourceLink(review.reel_url),el('p','Key visual takeaways','tag'),el('pre',review.takeaways||''));
        const observations=el('details');observations.append(el('summary','Timestamped observations'));
        const stamps=review.timestamps||[];
        if(stamps.length)observations.append(el('p',stamps.map(seconds=>{const value=Math.max(0,Math.floor(seconds));return Math.floor(value/60)+':'+String(value%60).padStart(2,'0');}).join(' · '),'compact-note'));
        observations.append(el('pre',review.observations||''),el('p',[review.provider,review.model].filter(Boolean).join(' · '),'compact-note'));
        item.append(observations);insights.append(item);
      }
      side.append(insights);
    }
    if(!p.sources.length)side.append(el('p','No materials yet. Add a creator-supplied transcript or notes below.','empty'));
    for(const s of p.sources){const item=el('details',undefined,'source-card');item.append(el('summary',s.title),sourceLink(s.url),el('p',s.kind+' · '+s.rights.replaceAll('_',' '),'tag'),el('pre',s.text),el('p',s.permission_note||'Original material recorded by operator.'));
      if(!['production','review','launched'].includes(p.status))item.append(action('Remove source',async()=>{assertCreatorSaved();assertSourceSaved();await api('/v1/creator-sources/remove',{project_id:p.id,source_id:s.id,version:p.version});await loadCreatorProjects();await openCreator(p.id);notice('Source removed.');}));side.append(item);}
    addCreatorSourceForm(side,p);
    const production=el('section',undefined,'production-box');production.append(el('h3','Make the product pack'),
      el('p','Saved source material becomes the brief. Review the draft with the creator before launch.','compact-note'));
    const model=creatorSelect('Writing model','provider',[['ollama','Local AI · requires running worker'],['gemini','Gemini · project quota'],['cloudflare','Cloudflare Llama 70B · account quota'],['demo','Offline fixture · not for sale']],'ollama');production.append(model);
    const queue=action(p.job_id?'Make a new draft edition':'Queue product draft',saveInCreatorWorkspace(async()=>{
      assertSourceSaved();
      if(!form.reportValidity())return;
      const saved=await saveCreatorForm(form,p);
      await loadCreatorProjects();await openCreator(saved.id,{afterSave:true});
      const result=await api('/v1/creator-projects/generate',{id:saved.id,version:saved.version,provider:model.querySelector('select').value,new_edition:!!p.job_id});
      await refresh();await openCreator(p.id,{afterSave:true});notice('Product queued. A running worker is needed to generate its chapters.');
    }),'');production.append(queue);
    if(p.job_id){production.append(el('p','Linked draft: '+p.job_state+' · '+p.job_provider),action('Open product draft',async()=>{await refresh();await showJob(p.job_id);view('studio');}));
      if(p.job_state==='ready')production.append(action('Download product pack',()=>download('/v1/export/'+p.job_id,'creator-product-pack.zip')),
        action('Create editable edition',async()=>{assertCreatorSaved();assertSourceSaved();const result=await api('/v1/creator-projects/fork',{id:p.id,version:p.version});await loadCreatorProjects();await openCreator(result.id);notice('Editable edition created. Previous approvals and downloads stay with the original.');}));
    }side.append(production);
    const log=el('details',undefined,'activity-log');log.append(el('summary','Collaboration history'));
    for(const a of p.activity)log.append(el('p',new Date(a.created*1000).toLocaleString()+' · '+a.message));side.append(log);
  }
  form.dataset.savedValues=creatorSnapshot(form);
  if(options.sourceDraft){const sourceForm=$('#creator-source-form');if(sourceForm){for(const [name,value] of Object.entries(options.sourceDraft)){if(name!=='transcript_file'&&sourceForm.elements[name])sourceForm.elements[name].value=value;}sourceForm.closest('details').open=true;}}
  area.scrollIntoView({block:'start',behavior:'auto'});
  document.dispatchEvent(new CustomEvent('studio:creator-editor',{detail:{id:p?.id||null}}));
}

function creatorSnapshot(form){return JSON.stringify([...new FormData(form)].map(([key,value])=>[key,typeof value==='string'?value:{name:value.name,size:value.size,lastModified:value.size?value.lastModified:0}]).sort((a,b)=>a[0].localeCompare(b[0])));}

window.addEventListener('beforeunload', event => {
  if ($('#creator-detail').hidden) return;
  const forms = document.querySelectorAll('#creator-project-form,#creator-source-form');
  if ([...forms].some(form => form.dataset.savedValues !== creatorSnapshot(form))) {
    event.preventDefault();
    event.returnValue = '';
  }
});

function assertCreatorSaved() {
  const form=$('#creator-project-form');
  if(form&&!$('#creator-detail').hidden&&form.dataset.savedValues!==creatorSnapshot(form))
    throw Error('Save your collaboration edits first, then continue.');
}

function assertSourceSaved() {
  const form=$('#creator-source-form');
  if(form&&!$('#creator-detail').hidden&&form.dataset.savedValues!==creatorSnapshot(form))
    throw Error('Save your source notes first, or use Discard unsaved edits.');
}

async function saveCreatorForm(form,p) {
  const data=Object.fromEntries(new FormData(form));
  data.design={palette:data.design_palette,layout:data.design_layout};delete data.design_palette;delete data.design_layout;
  if(data.design_accent)data.design.accent=data.design_accent;
  if(data.design_creator_label)data.design.creator_label=data.design_creator_label;
  delete data.design_accent;delete data.design_creator_label;
  data.creative_brief=Object.fromEntries(['voice','outcome','signature','visual_direction','avoid'].map(key=>[key,data['direction_'+key]||'']));
  for(const key of Object.keys(data))if(key.startsWith('direction_'))delete data[key];
  // Existing editions do not acquire an empty direction merely by being saved.
  if(!p?.creative_brief&&!Object.values(data.creative_brief).some(Boolean))delete data.creative_brief;
  data.chapter_count=Number(data.chapter_count);data.creator_share_bps=Math.round(Number(data.share)*100);delete data.share;
  if(p){data.id=p.id;data.version=p.version;}
  const saved=await api('/v1/creator-projects',data);
  form.dataset.savedValues=creatorSnapshot(form);
  return saved;
}

function addCreatorSourceForm(target,p) {
  if(['review','launched'].includes(p.status))return;
  const details=el('details',undefined,'source-intake');details.append(el('summary','Add notes or a transcript'));
  const form=el('form');form.id='creator-source-form';form.append(creatorField('Source title','title'),creatorField('Source / Reel URL','url','','url',true,2048),
    creatorSelect('Content type','kind',[['notes','Creator notes'],['transcript','Video transcript'],['caption','Post caption'],['article','Article excerpt']],'notes'),
    creatorSelect('Usage basis','rights',[['permission','Creator permission granted'],['owned','My original material'],['licensed','Licensed for adaptation'],['public_reference','Research only · permission pending']],'permission'),
    creatorField('Content / transcript (up to 5,000 characters)','text','','textarea',true,5000),
    optionalNote('Permission or license reference','permission_note'));
  const upload=creatorField('Or load a plain-text transcript','transcript_file','','file',false);const file=upload.querySelector('input');file.accept='.txt,.md,text/plain,text/markdown';
  file.addEventListener('change',safe(async()=>{const selected=file.files[0];if(!selected)return;if(selected.size>25000)throw Error('Choose a short text file and split longer transcripts into sources.');const text=await selected.text();if(text.length>5000)throw Error('Split this transcript into sources of at most 5,000 characters.');form.elements.text.value=text;notice('Text loaded locally. Review it before saving.');}));
  form.append(upload,el('p','Save collaboration edits before adding a source. Files are read as text in your browser; no video is downloaded.','compact-note'));
  const save=el('button','Save source');save.type='submit';form.append(save);
  form.dataset.savedValues=creatorSnapshot(form);
  form.addEventListener('submit',safe(saveInCreatorWorkspace(async()=>{
    assertCreatorSaved();
    const data = Object.fromEntries(new FormData(form));
    delete data.transcript_file;
    await api('/v1/creator-sources',{...data,project_id:p.id,version:p.version});
    form.dataset.savedValues = creatorSnapshot(form);
    await loadCreatorProjects();
    await openCreator(p.id,{afterSave:true});
    notice('Source saved.');
  })));
  details.append(form);target.append(details);
}

$('#brief-form').append(productDesignFields($('#brief-form')));
$('#brief-form').append(creativeDirectionFields());
view('creators');

// This is a public, non-secret fixture token. It cannot unlock an ordinary owner workspace.
if(document.body.dataset.workspaceMode==='preview') {
  const banner=el('p','Fictional-data preview · no background email, payment or generation workers.','preview-banner');
  document.querySelector('main').prepend(banner);
  const open=action('Open fictional preview',async()=>{
    token='creator-preview-only-token-000000000000000000';await refresh();
    $('#connection').hidden=true;$('#workspace').hidden=false;notice('Fictional preview opened. Nothing here is a real creator agreement or sale.');
  });
  $('#connection').append(open);
}
