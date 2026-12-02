// Optional local readers extend the existing authenticated workspace.
(() => {
  titles.readers='Web & video tools';
  const nav=el('button',titles.readers);nav.dataset.view='readers';$('#navigation').append(nav);
  const section=el('section',undefined,'view');section.id='view-readers';section.hidden=true;
  section.innerHTML=`<div class="section-heading"><div><span class="eyebrow">READ. REVIEW. CREATE.</span><h2>Your open-source research kit.</h2><p class="compact-note">Web discovery, creator posts and video evidence, with separate readiness checks.</p></div><span class="tag">Brave optional</span></div>
    <div id="reader-tools" class="readiness-grid"></div>
    <div class="columns reader-columns"><section class="panel"><h2>Read a video</h2>
      <p class="compact-note">Visual review samples 10 frames, denser in the opening seconds. No audio is sent. If local AI has no vision, frames go to Gemini Flash-Lite. Keep its API project on Free Tier to avoid paid usage; Google may use free-tier submissions to improve products.</p>
      <form id="reader-video-form"><label>Instagram Reel or YouTube video URL<input type="url" name="url" required></label>
        <label>Collaboration (optional)<select name="project_id"><option value="">Research library only</option></select></label>
        <label>Usage basis<select name="rights"><option value="permission">Creator permission granted</option><option value="owned">My original video</option><option value="licensed">Licensed for adaptation</option><option value="public_reference">Public research only</option></select></label>
        <label>Permission / research reference<textarea name="permission_note" rows="3" required maxlength="2000"></textarea></label>
        <label id="reader-speech-choice" hidden>Review mode<select name="mode" disabled><option value="frames">Visual review</option><option value="speech">Visual review and local speech</option></select></label>
        <label class="check"><input type="checkbox" name="permission_confirmed" required>I have permission or a valid basis to process this video.</label>
        <label class="check"><input type="checkbox" name="visual_review_confirmed" required>I approve sampled frames going to Gemini if needed, and have permission to share this content with it.</label><button>Queue visual review</button></form>
      <p class="compact-note">Video tasks run in the separate reader worker. A restricted video may still require owner setup; this does not bypass access controls.</p>
    </section><section class="panel"><h2>Instagram profiles & posts</h2><p id="instagram-readiness" class="compact-note"></p>
      <form id="reader-instagram-form"><label>Read action<select name="action"><option value="profile">Profile</option><option value="posts">Recent posts</option><option value="search">Search users</option></select></label><label>Username or search query<input name="query" required maxlength="300"></label><button>Read Instagram</button></form><div id="instagram-reader-results" class="stack"></div>
    </section></div><section class="panel reader-results-panel"><h2>Video reading queue</h2><div id="reader-video-tasks" class="stack"></div></section>`;
  $('#workspace').append(section);
  const researchButton=$('#research-search').querySelector('button');researchButton.textContent='Search web';
  $('#research-search').nextElementSibling.textContent='Uses your selected search provider. Agent Reach is the default; no Brave key is required.';
  let pending=false;

  async function loadReaders(){
    const [catalog,tasks,projects]=await Promise.all(['/v1/readers','/v1/video-tasks','/v1/creator-projects'].map(path=>api(path)));
    const focused=document.activeElement;
    if($('#reader-tools').contains(focused)||$('#reader-video-tasks').contains(focused))return;
    const projectById=new Map(projects.map(project=>[project.id,project]));
    $('#reader-tools').replaceChildren();
    for(const tool of catalog.tools){
      const card=el('section',undefined,'panel readiness-card');card.append(el('span',tool.installed?'Installed':'Not installed','tag'),el('h3',tool.name),el('p',tool.capabilities));
      const link=el('a','Open GitHub repository');link.href=tool.repository;link.target='_blank';link.rel='noreferrer';card.append(link);$('#reader-tools').append(card);
    }
    const videoForm=$('#reader-video-form');
    $('#reader-speech-choice').hidden=!catalog.speech_enabled;
    videoForm.elements.mode.disabled=!catalog.speech_enabled;
    populateSelect(videoForm.elements.project_id,[['','Research library only'],...projects.map(p=>[p.id,p.name+' · '+p.product_title])]);
    $('#instagram-readiness').textContent=catalog.instagram_enabled?'Owner-enabled Instagram session route. Experimental; platform limits apply.':'Session access is off. Complete owner-controlled Agent Reach setup/login before enabling this route. Web discovery works independently.';
    $('#reader-instagram-form button').disabled=!catalog.instagram_enabled;
    pending=tasks.some(t=>['queued','running'].includes(t.state));
    const target=$('#reader-video-tasks');target.replaceChildren();
    if(!tasks.length)target.append(el('p','No video tasks yet. Add a permitted short video above.','empty'));
    for(const task of tasks){
      const card=el('article',undefined,'card');card.append(el('h3',task.result.title||'Video reading'),el('span',task.state,'tag'),sourceLink(task.payload.url),el('p',task.error||task.result.note||'Waiting for a running reader worker.'));
      if(task.state==='ready'){
        card.append(el('p',(task.result.duration||'?')+' seconds · '+task.result.sheet_count+' contact sheets'));
        if(task.result.visual_review){
          const details=el('details');details.open=true;details.append(el('summary','AI visual review · '+task.result.visual_review.provider+' · '+task.result.visual_review.model),el('pre',task.result.visual_review.text));
          const timing=task.result.visual_review.timestamps||[];details.append(el('p',timing.length+' timestamped frames reviewed. No audio was sent.','compact-note'));card.append(details);
          const projectId=task.payload.project_id,project=projectById.get(projectId);
          const alreadyAttached=project?.visual_reviews?.some(review=>review.task_id===task.id);
          if(projectId&&project&&!alreadyAttached&&!['production','review','launched'].includes(project.status))card.append(action('Approve & attach to project',()=>{
            const dialog=modal('Approve Reel insights for '+project.name+'?');
            dialog.append(el('p','This saves timestamped visual observations and key takeaways to the creator project. The approved insights can inform its product brief. No audio or transcript is included.'));
            dialog.append(el('pre',task.result.visual_review.text.slice(0,5000)));
            const attachButton=action('Approve & attach to project',async()=>{
              await api('/v1/creator-projects/visual-review/attach',{task_id:task.id,project_id:project.id,version:project.version,approved:true});
              attachButton.remove();
              dialog.close();await refresh();notice('Approved visual insights attached to the creator project.');
            });
            dialog.append(attachButton);
          }));
        }
        for(let i=0;i<task.result.sheet_count;i++)card.append(action('View frame sheet '+(i+1),async()=>{
          const response=await fetch('/v1/video-sheet/'+task.id+'/'+i,{headers:{Authorization:'Bearer '+token}});
          if(!response.ok)throw Error('Frame sheet unavailable.');
          const blob=await response.blob(),reader=new FileReader();
          const data=await new Promise((resolve,reject)=>{reader.onload=()=>resolve(reader.result);reader.onerror=()=>reject(Error('Could not display the sheet.'));reader.readAsDataURL(blob);});
          const dialog=modal('Video evidence · sheet '+(i+1)),img=el('img');img.src=data;img.alt='Timestamped extracted frames. Review visual content before using it as evidence.';img.className='reader-sheet';dialog.append(img);
        }));
        if(task.result.transcript){
          const details=el('details');details.append(el('summary','Review extracted transcript'),el('pre',task.result.transcript));card.append(details);
          card.append(action('Use transcript in a product brief',()=>{
            const dialog=modal('Review transcript source');
            dialog.append(el('p','Use up to the first 5,000 characters as a source. Check transcription accuracy and adaptation rights.'),el('pre',task.result.transcript.slice(0,5000)));
            dialog.append(action('Add as an additional source',()=>{
              if(extraSources.some(s=>s.url===task.payload.url))throw Error('This video is already in your additional sources.');
              extraSources.push({title:task.result.title,url:task.payload.url,text:task.result.transcript.slice(0,5000),rights:task.payload.rights});
              contextCount();dialog.close();view('studio');notice('Transcript added to the current brief sources. Your primary source was preserved.');
            }),action('Replace the primary source',()=>{
              const form=$('#brief-form');form.elements.source_title.value=task.result.title;form.elements.source_url.value=task.payload.url;
              form.elements.source_text.value=task.result.transcript.slice(0,5000);form.elements.rights.value=task.payload.rights;
              dialog.close();view('studio');notice('Primary source replaced with the reviewed transcript excerpt.');
            }));
          }));
        }else card.append(el('p','Visual evidence only. No speech transcript was produced.','compact-note'));
      }
      target.append(card);
    }
    document.dispatchEvent(new CustomEvent('studio:readers-rendered'));
  }
  const refreshBeforeReaders=refresh;refresh=async()=>{await refreshBeforeReaders();await loadReaders();};
  $('#reader-video-form').addEventListener('submit',safe(async event=>{
    const form=event.currentTarget,data=Object.fromEntries(new FormData(form));data.permission_confirmed=form.elements.permission_confirmed.checked;data.visual_review_confirmed=form.elements.visual_review_confirmed.checked;
    if(!data.project_id)delete data.project_id;
    await api('/v1/video-tasks',data);notice('Video queued. The reader worker processes it without accessing browser cookies.');await loadReaders();
  }));
  $('#reader-instagram-form').addEventListener('submit',safe(async event=>{
    const rows=await api('/v1/readers/instagram',Object.fromEntries(new FormData(event.currentTarget)));
    const results=$('#instagram-reader-results');results.replaceChildren();
    if(!rows.length)results.append(el('p','No results returned.','empty'));
    for(const row of rows){const card=el('article',undefined,'card');card.append(el('h3',row.title||'Instagram result'),el('pre',row.text||'No readable text returned.'));if(row.url)card.append(sourceLink(row.url));results.append(card);}
  }));
  setInterval(()=>{if(token&&pending&&!document.hidden&&!section.hidden)loadReaders().catch(error=>notice(error.message,true));},8000);
  if(location.hash==='#readers')view('readers');
})();
