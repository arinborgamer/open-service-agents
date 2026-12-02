// A quieter shell around the existing workflows. No credentials or drafts in browser storage.
(() => {
  const names={home:'Home',creators:'Creators',studio:'Make',campaigns:'Inbox',more:'More',
    leads:'Find creators',research:'Saved material',readers:'Web & video',creative:'Draft choices',
    store:'Shop & payments',advisor:'Ask for help',setup:'Connections'};
  Object.assign(titles,names);
  const icons={home:'⌂',creators:'◉',studio:'◇',campaigns:'▤',more:'···'};
  const main=document.querySelector('main');main.id='main-content';
  const skip=el('a','Skip to workspace','skip-link');skip.href='#page-title';document.body.prepend(skip);
  const brand=$('.brand');brand.replaceChildren(el('span','✦','brand-mark'),el('strong','sW1TE'),el('span','Creator studio','brand-caption'));
  const navigation=$('#navigation');navigation.setAttribute('aria-label','Main');navigation.replaceChildren();
  for(const name of ['home','creators','studio','campaigns','more']){
    const button=el('button');button.type='button';button.dataset.view=name;
    const icon=el('span',icons[name],'nav-icon');icon.setAttribute('aria-hidden','true');
    button.append(icon,el('span',names[name],'nav-label'));navigation.append(button);
  }
  const footer=$('.rail footer');footer.replaceChildren(el('span','Your space to make things.'));

  const home=el('section',undefined,'view');home.id='view-home';
  home.innerHTML=`<section class="focus-hero"><div><span class="focus-kicker">YOUR CREATIVE SPACE</span><h2 class="focus-title">One good thing<br>at a time.</h2><p>Pick up where you left off.</p></div>
    <div class="focus-sculpture" aria-hidden="true"><div class="focus-orbit"></div><div class="focus-core"></div><div class="focus-page page-two"><i></i><i></i><i></i></div><div class="focus-page page-one"><span>✦</span><i></i><i></i></div></div></section>
    <section id="focus-next" class="next-step" aria-labelledby="next-step-title"></section>
    <section class="focus-paths" aria-labelledby="start-something-title"><div class="section-heading"><h2 id="start-something-title">Start something</h2><span class="subtle-note">Choose a path</span></div><div class="focus-actions" id="focus-path-actions"></div></section>
    <section class="home-lower" aria-labelledby="home-resume-title"><div class="section-heading"><h2 id="home-resume-title">Your recent work</h2><button type="button" id="home-all-creators" class="secondary">See all</button></div><div id="home-resume" class="resume-list"></div></section>`;
  $('#workspace').prepend(home);
  const paths=[['leads','◎','Find a creator','Start a connection.'],['studio','◇','Make a product','Shape your idea.'],['readers','▷','Read a video','Bring in useful material.']];
  for(const [name,icon,title,note] of paths){const button=el('button',undefined,'path-card');button.type='button';const symbol=el('span',icon,'path-icon');symbol.setAttribute('aria-hidden','true');button.append(symbol,el('span',title,'path-title'),el('span',note,'path-note'));button.addEventListener('click',()=>view(name));$('#focus-path-actions').append(button);}
  $('#home-all-creators').addEventListener('click',()=>view('creators'));

  const more=el('section',undefined,'view');more.id='view-more';more.hidden=true;
  more.append(el('h2','Everything else, when you need it.'),el('p','Your tools are still here.','subtle-note'));
  const launchers=el('div',undefined,'tool-launcher-grid');launchers.id='studio-more-menu';
  const tools=[['leads','Find creators','Search for a good fit.'],['research','Saved material','Keep your sources together.'],
    ['readers','Web & video','Read posts and video notes.'],['creative','Draft choices','Compare ideas and revisions.'],
    ['store','Shop & payments','Pages, orders and payouts.'],['advisor','Ask for help','Think through a question.'],['setup','Connections','See what still needs setup.']];
  for(const [name,title,note] of tools){const button=el('button',undefined,'tool-launcher');button.type='button';button.dataset.destination=name;button.append(el('strong',title),el('span',note));button.addEventListener('click',()=>view(name));launchers.append(button);}
  const preferences=el('section',undefined,'panel preference-card');preferences.append(el('h2','Make this space yours'));
  const decoration=el('label',undefined,'preference-option'),decorationCheck=el('input');decorationCheck.type='checkbox';decorationCheck.id='quiet-decoration';decoration.append(decorationCheck,el('span','Less decoration'));
  const help=el('label',undefined,'preference-option'),helpCheck=el('input');helpCheck.type='checkbox';helpCheck.id='show-help';help.append(helpCheck,el('span','Keep help notes open'));
  const docs=el('a','Project documentation');docs.href='https://github.com/arinborgamer/open-service-agents';docs.target='_blank';docs.rel='noreferrer';
  preferences.append(decoration,help,el('p','Your preference stays on this browser.','subtle-note'),docs);more.append(launchers,preferences);$('#workspace').append(more);
  function readPreference(name){try{return localStorage.getItem('studio-'+name)==='true';}catch{return false;}}
  function savePreference(name,value){try{localStorage.setItem('studio-'+name,String(value));}catch{/* Private browsing can disable preferences. */}}
  decorationCheck.checked=readPreference('quiet');helpCheck.checked=readPreference('help');
  document.body.dataset.decoration=decorationCheck.checked?'quiet':'glass';
  decorationCheck.addEventListener('change',()=>{document.body.dataset.decoration=decorationCheck.checked?'quiet':'glass';savePreference('quiet',decorationCheck.checked);});
  helpCheck.addEventListener('change',()=>{savePreference('help',helpCheck.checked);document.querySelectorAll('.help-details').forEach(d=>d.open=helpCheck.checked);});

  const headerTools=el('div',undefined,'section-tools');
  const quick=action('Go to…',()=>openPalette(),'secondary');quick.id='studio-quick-find';quick.setAttribute('aria-keyshortcuts','Control+k Meta+k');
  const refreshButton=$('#refresh');headerTools.append(quick,refreshButton);$('main>header').append(headerTools);
  const eyebrow=$('main>header .eyebrow');eyebrow.textContent=document.body.dataset.workspaceMode==='preview'?'DEMO SPACE':'YOUR STUDIO';
  const searchEntries=Object.entries(names);
  function openPalette(){
    const existing=$('#editor-dialog[open]');
    if(existing){if(existing.classList.contains('studio-palette'))existing.querySelector('input')?.focus();return;}
    const dialog=modal('Where would you like to go?');dialog.classList.add('studio-palette');
    dialog.addEventListener('keydown',event=>{if(event.key==='Escape'){event.preventDefault();event.stopPropagation();dialog.close();}});
    const label=field('Find a tool','tool-search','','search');label.querySelector('input').required=false;label.querySelector('input').placeholder='Try “video”, “shop” or “creator”';
    const results=el('div',undefined,'palette-results');dialog.append(label,results);
    function render(){const query=label.querySelector('input').value.toLowerCase();results.replaceChildren();for(const [name,title] of searchEntries.filter(([name,title])=>(name+' '+title).toLowerCase().includes(query))){results.append(action(title,()=>{dialog.close();view(name);}));}if(!results.children.length)results.append(el('p','No match. Try a shorter word.'));}
    label.addEventListener('input',render);render();label.querySelector('input').focus();
  }
  document.addEventListener('keydown',event=>{if((event.ctrlKey||event.metaKey)&&event.key.toLowerCase()==='k'){event.preventDefault();openPalette();}});
  document.addEventListener('studio:viewchange',event=>{
    const primary=['home','creators','studio','campaigns'].includes(event.detail.name)?event.detail.name:'more';
    navigation.querySelectorAll('[data-view]').forEach(button=>{const current=button.dataset.view===primary;button.classList.toggle('active',current);if(current)button.setAttribute('aria-current','page');else button.removeAttribute('aria-current');});
  });

  function helpDisclosure(root,selector=':scope > p.compact-note, :scope > p.footnote'){
    if(!root)return;
    const paragraphs=[...root.querySelectorAll(selector)].filter(p=>!p.closest('details'));
    if(!paragraphs.length)return;
    const details=el('details',undefined,'help-details');details.append(el('summary','Helpful details'));details.open=helpCheck.checked;
    paragraphs[0].before(details);for(const p of paragraphs)details.append(p);
  }
  function groupFields(form,title,fieldNames){
    const nodes=[...new Set(fieldNames.map(name=>form.elements[name]?.closest('label')?.parentElement?.classList.contains('form-row')?form.elements[name].closest('.form-row'):form.elements[name]?.closest('label')).filter(Boolean))];
    if(!nodes.length)return null;
    const details=el('details',undefined,'help-details form-options');details.append(el('summary',title));
    nodes[0].before(details);for(const node of nodes)details.append(node);return details;
  }
  function revealInvalid(input){
    let parent=input.parentElement;
    while(parent){if(parent.matches('details'))parent.open=true;if(parent.classList.contains('wizard-panel'))input.form?.dispatchEvent(new CustomEvent('studio:show-step',{detail:{index:Number(parent.dataset.step)}}));parent=parent.parentElement;}
  }
  document.addEventListener('invalid',event=>revealInvalid(event.target),true);

  function prepareCreatorEditor(){
    const form=$('#creator-project-form');if(!form||form.dataset.simplified)return;form.dataset.simplified='true';
    groupFields(form,'Format & length',['format','chapter_count']);
    groupFields(form,'Agreement & creator share',['share','agreement_notes','approval_notes']);
    groupFields(form,'Private notes',['notes']);
    helpDisclosure(form);helpDisclosure($('.creator-materials'));helpDisclosure($('.production-box'));
    const heading=$('#creator-detail h2');heading.tabIndex=-1;heading.focus({preventScroll:true});
  }
  document.addEventListener('studio:creator-editor',prepareCreatorEditor);
  const boardNote=$('.creator-pipeline .compact-note');if(boardNote)boardNote.textContent='Keep one clear next step for each creator.';
  const addCreator=$('#add-creator-project');if(addCreator){addCreator.textContent='Add creator';$('.creator-pipeline .section-heading .tag')?.remove();$('.creator-pipeline .section-heading').append(addCreator);}
  const originalSummary=$('#creator-summary');if(originalSummary){originalSummary.setAttribute('aria-live','off');originalSummary.classList.add('secondary-summary');}

  function prepareReaders(){
    $('#reader-tools')?.querySelectorAll('.readiness-card').forEach(card=>helpDisclosure(card,':scope > p'));
    helpDisclosure($('#view-readers .reader-columns > section:first-child'));
    helpDisclosure($('#view-readers > .section-heading > div'));
    const note=$('#instagram-readiness');if(note&&!note.dataset.simplified){
      const details=el('details',undefined,'help-details');details.open=helpCheck.checked;details.append(el('summary','About account access'));note.before(details);details.append(note);note.dataset.simplified='true';
      const short=el('p','A separate business account is optional. Check account access before connecting.','subtle-note');details.before(short);
    }
  }
  document.addEventListener('studio:readers-rendered',prepareReaders);

  const loginHelp=$('#connection p');if(loginHelp){const details=el('details',undefined,'help-details');details.append(el('summary','Where is my workspace key?'));loginHelp.before(details);details.append(loginHelp);}
  $('#connection h2').textContent='Open your studio';
  $('#login label').firstChild.textContent='Workspace key';
  const previewBanner=$('.preview-banner');if(previewBanner)previewBanner.textContent='Demo · fictional data';
  const bottomNote=$('main > .footnote');if(bottomNote){const details=el('details',undefined,'help-details workspace-help');details.append(el('summary','About this workspace'));bottomNote.before(details);details.append(bottomNote);}
  const runtime=$('#runtime');if(runtime){const details=el('details',undefined,'help-details runtime-details');details.append(el('summary','Connection details'));runtime.before(details);details.append(runtime);}
  helpDisclosure($('#view-creative > .panel'),':scope > p');
  const setupHeading=$('#view-setup > h2');if(setupHeading)setupHeading.textContent='Three connections. One step at a time.';
  const videoHeading=$('#view-readers > .section-heading h2');if(videoHeading)videoHeading.textContent='Bring useful things in.';

  function makeWizard(){
    const form=$('#brief-form'),children=[...form.children];
    form.noValidate=true; // Validate one step at a time, including implicit Enter submission.
    const stepper=el('nav',undefined,'focus-stepper');stepper.setAttribute('aria-label','Make a product');
    const panels=['Your idea','Your material','Create your draft'].map((title,index)=>{const panel=el('section',undefined,'wizard-panel');panel.dataset.step=String(index);panel.append(el('h3',title));return panel;});
    const basics=new Set(['topic','audience','problem']),sources=new Set(['source_title','source_url','source_text','rights']);
    for(const child of children){const inputs=[...child.querySelectorAll('input,select,textarea')].map(input=>input.name);const index=inputs.some(name=>basics.has(name))?0:inputs.some(name=>sources.has(name))||child.id==='context-note'?1:2;panels[index].append(child);}
    form.prepend(stepper);form.append(...panels);
    const stepReview=el('p',undefined,'step-review');panels[2].prepend(stepReview);
    let current=0;
    function show(index,focus=true){current=Math.max(0,Math.min(2,index));panels.forEach((panel,i)=>panel.hidden=i!==current);stepper.querySelectorAll('button').forEach((button,i)=>{if(i===current)button.setAttribute('aria-current','step');else button.removeAttribute('aria-current');});
      stepReview.textContent=(form.elements.topic.value||'Your product')+' · '+(form.elements.format.value||'workbook');if(focus){const h=panels[current].querySelector('h3');h.tabIndex=-1;h.focus({preventScroll:true});}}
    function validStep(){const invalid=[...panels[current].querySelectorAll('input,select,textarea')].find(input=>input.willValidate&&!input.validity.valid);if(invalid){invalid.reportValidity();return false;}return true;}
    for(const [index,label] of ['Idea','Material','Create'].entries()){
      const button=el('button');button.type='button';button.append(el('span',String(index+1),'step-index'),el('span',label));button.addEventListener('click',()=>{if(index<=current){show(index);return;}for(let i=0;i<index;i++){const invalid=[...panels[i].querySelectorAll('input,select,textarea')].find(input=>input.willValidate&&!input.validity.valid);if(invalid){show(i,false);invalid.reportValidity();return;}}show(index);});stepper.append(button);
      const controls=el('div',undefined,'wizard-controls');if(index>0)controls.append(action('Back',()=>show(index-1)));
      if(index<2)controls.append(action('Next',()=>{if(validStep())show(index+1);},''));panels[index].append(controls);
    }
    form.addEventListener('studio:show-step',event=>show(event.detail.index,false));
    form.addEventListener('submit',event=>{if(current<2){event.preventDefault();event.stopImmediatePropagation();if(validStep())show(current+1);return;}const invalid=[...form.elements].find(input=>input.willValidate&&!input.validity.valid);if(invalid){event.preventDefault();event.stopImmediatePropagation();revealInvalid(invalid);invalid.reportValidity();}},true);
    form.addEventListener('input',()=>{stepReview.textContent=(form.elements.topic.value||'Your product')+' · '+form.elements.format.value;});
    groupFields(form,'Writing options',['provider','chapter_count']);
    helpDisclosure(panels[1]);helpDisclosure(panels[2]);show(0,false);
  }
  makeWizard();

  let homeOverview=null,operationStatus=null;
  const connectionSummary=el('section',undefined,'panel collaboration-attention');connectionSummary.id='home-connections';connectionSummary.hidden=true;
  $('#focus-next').after(connectionSummary);
  function renderHome(){
    connectionSummary.replaceChildren();connectionSummary.hidden=!operationStatus;
    if(operationStatus){
      const labels=el('div');labels.append(el('h3','Your connections'),el('p',
        (operationStatus.live_collection_enabled?'Payments: live enabled':'Payments: test / off')+' · '+
        (operationStatus.mail_sending_enabled?'Email: sending enabled':'Email: paused')));
      if(operationStatus.failed_tasks)labels.append(el('p',operationStatus.failed_tasks+' tasks need a look.'));
      connectionSummary.append(labels,action('Check connections',()=>view('setup'),'secondary'));
    }
    const projects=creatorProjects||[],jobs=homeOverview?.jobs||[];
    const review=projects.find(p=>p.status==='review'),active=projects.find(p=>['production','agreed','discussion'].includes(p.status));
    const next=$('#focus-next'),copy=el('div',undefined,'next-step-copy');copy.append(el('span','NEXT UP','focus-kicker'));next.replaceChildren();
    const title=el('h2',review?'A draft is ready for a look.':active?'Keep your next step small.':'Start with one creator.');title.id='next-step-title';
    const description=el('p',review?review.product_title:active?(active.next_action||active.product_title):'Find someone whose work you can turn into something useful.');
    const button=action(review?'Review the draft':active?'Continue collaboration':'Find a creator',async()=>{if(review||active){assertCreatorSaved();assertSourceSaved();view('creators');await openCreator((review||active).id);}else view('leads');},'');copy.append(title,description);next.append(copy,button);
    const resume=$('#home-resume');resume.replaceChildren();
    for(const project of projects.slice(0,3)){const row=el('button',undefined,'resume-item');row.type='button';row.append(el('strong',project.name),el('span',project.product_title),el('small',creatorStages[project.status]));row.addEventListener('click',safe(async()=>{assertCreatorSaved();assertSourceSaved();view('creators');await openCreator(project.id);}));resume.append(row);}
    if(!projects.length)resume.append(el('p','Your collaborations will appear here.','empty'));
    home.dataset.savedDrafts=String(jobs.length);
  }
  const beforeRefresh=refresh;refresh=async()=>{await beforeRefresh();[homeOverview,operationStatus]=await Promise.all([api('/v1/overview'),api('/v1/operations')]);renderHome();};
  const beforeProjects=loadCreatorProjects;loadCreatorProjects=async()=>{await beforeProjects();renderHome();};
  const beforeReadiness=loadReadiness;loadReadiness=async()=>{await beforeReadiness();$('#view-setup .readiness-card')?.parentElement?.querySelectorAll('.readiness-card').forEach(card=>helpDisclosure(card,':scope > p'));if(helpCheck.checked)$('#view-setup').querySelectorAll('.help-details').forEach(details=>details.open=true);};
  const beforeNotice=notice;notice=(text,error=false)=>{const shorter={'Workspace unlocked.':'You’re in.','Fictional preview opened. Nothing here is a real creator agreement or sale.':'Demo opened.','Collaboration saved.':'Saved.','Source saved. No external content fetched.':'Material saved.'};beforeNotice(shorter[text]||text,error);$('#notice').setAttribute('role',error?'alert':'status');$('#notice').setAttribute('aria-live',error?'assertive':'polite');};
  renderHome();
  const initial=location.hash.slice(1);view(names[initial]?initial:'home',{focus:false});
})();
