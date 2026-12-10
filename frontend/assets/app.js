/* MediaPilot CH031 — dependency-free browser client, usable offline on localhost.
   All data is supplied by authenticated backend API. No synthetic 'live' labels. */
'use strict';
const state={token:sessionStorage.getItem('mp-token')||'',role:sessionStorage.getItem('mp-role')||'',
  campaigns:[],campaign:null,review:null,explanation:null,channels:[],view:'overview',config:null,loading:false};
const $=(q)=>document.querySelector(q);
const $$=(q)=>Array.from(document.querySelectorAll(q));
const esc=x=>String(x??'').replace(/[&<>"']/g,c=>({'&':'&amp;','<':'&lt;','>':'&gt;','"':'&quot;',"'":'&#39;'}[c]));
const USD=c=>new Intl.NumberFormat('en-US',{style:'currency',currency:'USD',maximumFractionDigits:0}).format((c||0)/100);
const USD2=c=>new Intl.NumberFormat('en-US',{style:'currency',currency:'USD',minimumFractionDigits:2}).format((c||0)/100);
const number=n=>new Intl.NumberFormat('en-US',{maximumFractionDigits:0}).format(n||0);
const pct=n=>n===null||n===undefined?'N/A':`${Number(n).toFixed(1)}%`;
const signed=c=>(c>=0?'+':'−')+USD(Math.abs(c));
const roleCaps=s=>s ? s[0].toUpperCase()+s.slice(1) : 'Guest';
const channelNames={search:'Paid Search',social:'Paid Social',ctv:'Connected TV',display:'Display',audio:'Digital Audio'};
const colors={search:'#5A8FF4',social:'#9B81F4',ctv:'#42B9B4',display:'#EAAA5A',audio:'#F17D9F'};
const $id=id=>document.getElementById(id);
function toast(message,error=false){let el=$('#toast');el.textContent=message;el.className='toast show'+(error?' error':'');clearTimeout(window.__toastId);window.__toastId=setTimeout(()=>el.classList.remove('show'),4800)}
async function api(path,opts={}){
 const headers={...(opts.headers||{})}; if(state.token)headers.Authorization=`Bearer ${state.token}`;
 if(opts.body&&!(opts.body instanceof FormData))headers['Content-Type']='application/json';
 const base=(state.config?.apiBase||'').replace(/\/$/,'');
 let resp;try{resp=await fetch(base+path,{...opts,headers});}catch(e){throw new Error('Cannot contact the API. Check the local server and network connection.')}
 if(!resp.ok){let data;try{data=await resp.json()}catch{data={detail:`HTTP ${resp.status}`}}
  const detail=typeof data.detail==='string'?data.detail:Array.isArray(data.detail)?data.detail.map(d=>`${(d.loc||[]).join('.')}: ${d.msg}`).join('; '):`HTTP ${resp.status}`;
  if(resp.status===401 && !path.includes('auth/demo')){sessionStorage.removeItem('mp-token');state.token='';openRoleModal()}
  throw new Error(detail)}
 return resp.headers.get('content-type')?.includes('application/json')?resp.json():resp;
}
async function boot(){
 try{const r=await fetch('/config.json');state.config=r.ok?await r.json():{mode:'local-demo',apiBase:''}}catch{state.config={mode:'local-demo',apiBase:''}}
 wire();
 if(state.config.mode==='aws' && new URLSearchParams(window.location.search).has('code')){
  try{await handleAwsCallback()}catch(e){toast(e.message,true)}
 }
 if(state.token){try{await refreshAll();return}catch(e){console.warn('Stored session invalid',e);state.token=''}}
 openRoleModal();renderEmptyLanding();
}
function openRoleModal(){
 if(state.config?.mode==='aws'){
  $('#roleOverlay .role-options').innerHTML='<button class="btn btn-primary" id="awsLoginButton">Sign in securely with Amazon Cognito →</button>';
  $('#roleOverlay .modal-note').textContent='AWS STAGING · Cognito OIDC authorization code + PKCE. Authorized Cognito groups determine privileges.';
 }
 $('#roleOverlay').classList.remove('hidden');
}
function base64url(bytes){return btoa(String.fromCharCode(...new Uint8Array(bytes))).replace(/\+/g,'-').replace(/\//g,'_').replace(/=+$/,'')}
async function awsLogin(){
 const c=state.config;
 if(!c?.cognitoDomain||!c?.clientId||!c?.redirectUri){toast('AWS Cognito config.json incomplete',true);return}
 const arr=crypto.getRandomValues(new Uint8Array(32));const verifier=base64url(arr);
 const digest=await crypto.subtle.digest('SHA-256',new TextEncoder().encode(verifier));
 const challenge=base64url(digest);const stateNonce=base64url(crypto.getRandomValues(new Uint8Array(18)));
 sessionStorage.setItem('mp-pkce',verifier);sessionStorage.setItem('mp-state',stateNonce);
 const p=new URLSearchParams({client_id:c.clientId,response_type:'code',scope:'openid email profile',redirect_uri:c.redirectUri,code_challenge:challenge,code_challenge_method:'S256',state:stateNonce});
 window.location.assign(c.cognitoDomain.replace(/\/$/,'')+'/oauth2/authorize?'+p);
}
async function handleAwsCallback(){
 const c=state.config,q=new URLSearchParams(window.location.search);
 const received=q.get('state'),expected=sessionStorage.getItem('mp-state'),verifier=sessionStorage.getItem('mp-pkce');
 if(!received||!expected||received!==expected||!verifier)throw new Error('Invalid OAuth state or missing PKCE session');
 sessionStorage.removeItem('mp-state');sessionStorage.removeItem('mp-pkce');
 const form=new URLSearchParams({grant_type:'authorization_code',client_id:c.clientId,code:q.get('code'),redirect_uri:c.redirectUri,code_verifier:verifier});
 const resp=await fetch(c.cognitoDomain.replace(/\/$/,'')+'/oauth2/token',{method:'POST',headers:{'Content-Type':'application/x-www-form-urlencoded'},body:form});
 if(!resp.ok)throw new Error('Cognito token exchange failed; check callback URL, client and PKCE setup');
 const result=await resp.json();if(!result.access_token)throw new Error('Missing access token');
 state.token=result.access_token;sessionStorage.setItem('mp-token',state.token);
 history.replaceState(null,'',window.location.pathname);
}
async function signin(role){try{const r=await api('/api/auth/demo?role='+encodeURIComponent(role),{method:'POST'});state.token=r.token;state.role=r.role;sessionStorage.setItem('mp-token',r.token);sessionStorage.setItem('mp-role',r.role);$('#roleOverlay').classList.add('hidden');await refreshAll();toast('Signed in as '+roleCaps(role)+' · local synthetic demo')}catch(e){toast(e.message,true)}}
async function refreshAll(preferred){state.loading=true;
 try{const [identity,channels,campaigns]=await Promise.all([api('/api/status'),api('/api/channels'),api('/api/campaigns')]);state.role=identity.role;sessionStorage.setItem('mp-role',identity.role);state.channels=channels;state.campaigns=campaigns;
  const id=preferred||state.campaign?.id||campaigns[0]?.id;
  if(state.campaign?.id!==id)state.explanation=null;
  if(id){state.campaign=await api('/api/campaigns/'+id);state.review=await api('/api/campaigns/'+id+'/review')}
  else{state.campaign=null;state.review=null}
  updateSide();render();
 }catch(e){toast(e.message,true);throw e}finally{state.loading=false}}
async function loadCampaign(id){try{await refreshAll(id)}catch{}}
function updateSide(){const me=state.campaign;
 $('#sidebarRole').textContent=roleCaps(state.role)+(state.config?.mode==='aws'?' · AWS':' · Demo');$('#sidebarMode').textContent=(state.config?.mode==='aws'?'AWS staging':'Local demo')+' · '+(state.campaign?.data_label?.includes('SYNTHETIC')?'Synthetic data':'Private workspace');$('#topAvatar').textContent=(state.role||'MP').slice(0,2).toUpperCase();
 $('#campaignSideList').innerHTML=state.campaigns.map(c=>`<button class="campaign-side ${me?.id===c.id?'active':''}" data-campaign="${esc(c.id)}"><span class="campaign-bullet"></span><span>${esc(c.name)}</span></button>`).join('')||'<div class="mini-loading">No campaigns yet</div>';
 const pending=me?.recommendations?.filter(x=>x.status==='pending_review').length||0;$('#pendingCount').textContent=pending;
 const label={overview:'Overview',planning:'Media planning',performance:'Performance',optimization:'Optimization',audit:'Audit trail'};
 $('#crumbPage').textContent=label[state.view];$$('.nav-item').forEach(b=>b.classList.toggle('active',b.dataset.view===state.view));
 $('#newCampaignSide').disabled=!['planner','admin'].includes(state.role);
}
function switchView(view){state.view=view;updateSide();render();$('#sidebar').classList.remove('open');$('#mobileBackdrop')?.classList.remove('show')}
function header(kicker,title,desc,buttons=''){return `<div class="page-header"><div><div class="eyebrow">${esc(kicker)}</div><h1>${esc(title)}</h1><p>${esc(desc)}</p></div><div class="actions">${buttons}</div></div>`}
const action=(id,label,cls='btn-outline',disabled=false)=>`<button class="btn ${cls}" id="${id}" ${disabled?'disabled':''}>${label}</button>`;
function noData(){return `<div class="empty"><div class="empty-icon">◈</div><h3>No campaign selected</h3><p>Create a brief to generate your first constraints-validated channel mix. The sample campaign is loaded on local start.</p>${action('newCampaignEmpty','＋ New campaign','btn-primary')}</div>`}
function renderEmptyLanding(){$('#mainContent').innerHTML=header('NXT24 / CH031','Media intelligence, without guesswork.','Choose a local demo persona to begin.')+`<div class="panel">${noData()}</div>`}
function banner(c){return `<section class="hero"><div class="hero-text"><div class="hero-tag">CAMPAIGN INTELLIGENCE&nbsp; / &nbsp;${esc(c.objective.toUpperCase())}</div><h2>${esc(c.name)}</h2><p>Evidence-led planning for <b>${esc(c.client)}</b>. Every allocation is constraint-checked, and every optimization requires human review.</p><div class="hero-meta"><b>${esc(c.market)}</b><i></i><span>${esc(c.start_date)} to ${esc(c.end_date)}</span><i></i><span>${esc(c.currency)}</span></div></div><button class="hero-button" id="viewPlanHero">Explore media plan →</button></section>`}
function stats(c,r){const planned=c.plan?.projection?.total;
 const xs=[['Total campaign budget',USD(c.budget_cents),'Approved brief ceiling','◇'],['Allocated budget',c.plan? '100%':'—',c.plan?'Exact constraint reconciliation':'Generate a plan','◫'],['Observed spend',r?.as_of?USD(r.total_spent_cents):'—',r?.as_of?`Through ${r.as_of}`:'No actual performance imported','⌁'],['Flags to investigate',String(r?.anomalies?.length||0),r?.anomalies?.length?'Compared with linear pacing':'No known pacing exceptions','⚑']];
 return `<div class="stat-grid">${xs.map(x=>`<article class="stat-card"><div class="stat-top"><div class="stat-label">${x[0]}</div><div class="stat-glyph">${x[3]}</div></div><div class="stat-value">${esc(x[1])}</div><div class="stat-note">${esc(x[2])}</div></article>`).join('')}</div>`}
function allocation(c){if(!c.plan)return `<div class="panel"><div class="panel-header"><div><h3>Recommended media mix</h3></div></div>${noPlan()}</div>`;
 const amounts=c.plan.amounts,total=c.budget_cents;
 return `<section class="panel"><div class="panel-header"><div><h3>Recommended media mix</h3><p>Deterministic allocation · within approved guardrails</p></div><span class="micro-badge">${c.plan_version===1?'INITIAL PLAN':'APPROVED SIMULATION'}</span></div><div class="stack-bar" aria-label="Channel allocation shares">${Object.entries(amounts).filter(([k,v])=>v>0).map(([k,v])=>`<div class="stack-segment" style="width:${v/total*100}%;background:${colors[k]}" title="${esc(channelNames[k])}: ${USD(v)}"></div>`).join('')}</div><div class="allocation-list">${Object.entries(amounts).map(([k,v])=>`<div class="allocation-row"><span class="allocation-name"><i class="legend-dot" style="background:${colors[k]}"></i>${esc(channelNames[k])}</span><span class="allocation-values"><strong>${USD(v)}</strong><span>${pct(v/total*100)}</span></span></div>`).join('')}</div><div class="panel-footer"><span>Allocation total = ${USD(total)} · exact cent reconciliation</span><button class="text-link" data-goto="planning">View full plan →</button></div></section>`}
function insights(c,r){let bullets=[];
 if(r?.anomalies?.length){bullets=r.anomalies.slice(0,3).map(a=>({warn:a.kind==='overpacing',label:`${channelNames[a.channel]} ${a.kind==='overpacing'?'is overpacing':'is underpacing'}`,note:`${a.delta_pct>0?'+':''}${a.delta_pct}% compared with linear expected spend · ${signed(a.delta_cents)} variance.`}))}
 if(!bullets.length)bullets.push({warn:false,label:'No significant spend deviations found',note:'Import a performance replay to evaluate observed spend against the approved plan.'});
 if(c?.plan)bullets.push({warn:false,label:'Human approval is mandatory',note:'No budget changes can be published. Approvals update only a simulated plan with a versioned audit trail.'});
 return `<section class="panel"><div class="panel-header"><div><h3>Intelligence feed</h3><p>Signals and guardrails · with evidence</p></div><span class="micro-badge amber">RULES + EVIDENCE</span></div><div class="insight-list">${bullets.map(i=>`<div class="insight-item"><div class="insight-icon ${i.warn?'warn':''}">${i.warn?'!':'✧'}</div><div><b>${esc(i.label)}</b><p>${esc(i.note)}</p></div></div>`).join('')}</div><div class="panel-footer"><span>Observed ≠ projected · No causal claims</span><button class="text-link" data-goto="performance">Review evidence →</button></div></section>`}
function noPlan(){return `<div class="empty"><div class="empty-icon">◇</div><h3>No plan generated</h3><p>Run the constraints validator and media mix recommendation. You can adjust channel bounds in the brief before creating your campaign.</p>${action('generatePlan','Generate media plan','btn-primary',!['planner','admin'].includes(state.role))}</div>`}
function timeline(c){return `<div class="quick-steps"><div class="quick-step"><div class="number">01</div><div><b>Plan with constraints</b><p>Generate a mix that adds up exactly and respects channel eligibility.</p></div></div><div class="quick-step"><div class="number">02</div><div><b>Explain real changes</b><p>Import daily performance and compare observations to the pacing baseline.</p></div></div><div class="quick-step"><div class="number">03</div><div><b>Approve with evidence</b><p>Prepare revised allocations, then apply to a simulation after reviewer sign-off.</p></div></div></div>`}
function overview(c,r){return header('CAMPAIGN / AT A GLANCE','Your media command center','A single workspace for planning, signal analysis and accountable decisions.',action('newCampaign','＋ New campaign','btn-primary',!['planner','admin'].includes(state.role)))+banner(c)+stats(c,r)+`<div class="grid-2">${allocation(c)}${insights(c,r)}</div>`+timeline(c)+notice('Scenario forecasts use illustrative DEMO benchmark assumptions. Actual campaign data, approved references and integrations are not included. The application does not write to live ad platforms.');}
function notice(body,warn=false){return `<div class="notice-bar ${warn?'warn':''}"><span class="notice-icon">${warn?'⚠':'ⓘ'}</span><div>${body}</div></div>`}
function planning(c){let h=header('STRATEGY / PLANNING','Build the right mix','Constraint-validated allocations with explicit projections, benchmarks and assumptions.',`${action('exportCSV','↓ Export CSV','btn-outline',!c.plan)}${action('exportJSON','↓ Export JSON','btn-outline',!c.plan)}${action('newCampaign','＋ New campaign','btn-primary',!['planner','admin'].includes(state.role))}`);
 if(!c.plan)return h+`<div class="panel">${noPlan()}</div>`;
 const ref=c.plan.projection,total=ref.total;
 h+=`<div class="stat-grid"><article class="stat-card"><div class="stat-label">Total allocated</div><div class="stat-value">${USD(total.spend_cents)}</div><div class="stat-note">Equals approved budget</div></article><article class="stat-card"><div class="stat-label">Projected impressions</div><div class="stat-value">${number(total.impressions)}</div><div class="stat-note">Illustrative reference rates</div></article><article class="stat-card"><div class="stat-label">Projected clicks</div><div class="stat-value">${number(total.clicks)}</div><div class="stat-note">Not observed performance</div></article><article class="stat-card"><div class="stat-label">Projected conversions</div><div class="stat-value">${number(total.conversions)}</div><div class="stat-note">Scenario range, not guarantee</div></article></div>`;
 h+=`<div class="panel wide-panel"><div class="panel-header"><div><h3>Allocation & projection detail</h3><p>Modelled outputs · hypotheses rather than measured outcomes</p></div><span class="micro-badge">PROJECTED ONLY</span></div><div class="table-wrap"><table class="data-table"><thead><tr><th>CHANNEL</th><th>ALLOCATION</th><th>SHARE</th><th>CPM ASSUMPTION</th><th>IMPRESSIONS</th><th>CLICKS</th><th>CONVERSIONS</th><th>CONVERSION RANGE</th></tr></thead><tbody>${Object.entries(ref.channels).map(([k,v])=>`<tr><td><i class="data-dot" style="background:${colors[k]}"></i><strong>${channelNames[k]}</strong></td><td>${USD2(v.spend_cents)}</td><td>${pct(v.share_pct)}</td><td>$${Number(v.cpm).toFixed(2)}</td><td>${number(v.impressions)}</td><td>${number(v.clicks)}</td><td><strong>${number(v.conversions)}</strong></td><td>${number(v.range_low)}–${number(v.range_high)}</td></tr>`).join('')}</tbody></table></div></div>`;
 h+=`<div class="grid-2"><section class="panel"><div class="panel-header"><div><h3>Allocation guardrails</h3><p>Every condition is independently checked</p></div><span class="micro-badge teal">VALID</span></div>${c.constraints.map(x=>`<div class="rule-card"><span><i class="data-dot" style="background:${colors[x.channel]}"></i>${channelNames[x.channel]}</span><b>${x.eligible?`${x.min_pct}%–${x.max_pct}%`:'Excluded'} · ${pct(c.plan.amounts[x.channel]/c.budget_cents*100)}</b></div>`).join('')}</section><section class="panel"><div class="panel-header"><div><h3>Planning assumptions</h3><p>Explainability and provenance</p></div></div><div class="explanation"><b>Allocation method</b><br/>${esc(c.plan.method)}<br/><br/><b>Prediction caveat</b><br/>${esc(c.plan.projection.assumptions)}<br/><br/><b>Evidence classification</b><br/>${esc(c.data_label)}</div></section></div>`;
 const baseline=c.plan.baseline;
 if(baseline){const current=ref.total,prior=baseline.projection.total;
  const target=c.objective==='reach'?'impressions':c.objective==='traffic'?'clicks':'conversions';
  h+=`<section class="panel wide-panel"><div class="panel-header"><div><h3>Fair-share baseline comparison</h3><p>Both scenarios evaluated using identical hypothetical reference rates — NOT measured business lift</p></div><span class="micro-badge">MODEL COMPARISON</span></div><div class="quick-steps"><div class="quick-step"><div class="number">01</div><div><b>Fair-share comparator</b><p>${number(prior[target])} projected ${target}<br/>${USD(prior.spend_cents)} allocation</p></div></div><div class="quick-step"><div class="number">02</div><div><b>Recommended heuristic</b><p>${number(current[target])} projected ${target}<br/>${USD(current.spend_cents)} allocation</p></div></div><div class="quick-step"><div class="number">03</div><div><b>Same-model difference</b><p>${current[target]-prior[target]>=0?'+':''}${number(current[target]-prior[target])} illustrative ${target}<br/>No verified incremental lift</p></div></div></div><div class="explanation">${esc(baseline.notice)}</div></section>`;
 }
 return h+notice('<b>Performance projections are explicitly hypothetical.</b> For a real campaign, replace demonstration benchmarks with authorized, dated planning references and validate model predictions against observed results.',true)}
function chart(r){if(!r?.daily?.length)return `<div class="empty"><div class="empty-icon">⌁</div><h3>No performance records</h3><p>Upload daily performance CSV to start the observed spend analysis.</p></div>`;
 const daily=r.daily;const mx=Math.max(...daily.map(d=>d.spend_cents),1)*1.20;
 return `<div class="chart-wrap"><div class="chart-bars">${daily.map((d,i)=>`<div class="chart-group"><div class="chart-bar-pair"><div class="chart-bar" style="height:${Math.max(2,Math.round((r.total_spent_cents/daily.length)/mx*100))}%" title="Average daily spend"></div><div class="chart-bar actual" style="height:${Math.max(2,Math.round(d.spend_cents/mx*100))}%" title="Observed ${USD(d.spend_cents)}"></div></div><label>${esc(d.date.slice(5))}</label></div>`).join('')}</div></div><div class="chart-legend"><span>Average observed</span><span>Daily observed</span></div>`}
function performance(c,r){let h=header('INTELLIGENCE / PERFORMANCE','Understand what changed','Inspect observed channel results, pacing deviations and supporting records.',`${action('explainPerformance','✦ Explain signals','btn-outline',!c.performance?.length)}${action('importCSV','↑ Import CSV','btn-primary',!['planner','admin'].includes(state.role))}`);
 h+=`<div class="stat-grid">${[['Observed spend',USD(r?.total_spent_cents||0),r?.as_of?`Data through ${r.as_of}`:'No rows'],['Remaining budget',USD(r?.remaining_cents??c.budget_cents),'Past spend cannot be reassigned'],['Flight elapsed',r?.pace_pct!=null?pct(r.pace_pct):'—','Linear baseline only'],['Anomaly flags',r?.anomalies?.length||0,'Rule-triggered; not causation']].map(([a,b,d])=>`<div class="stat-card"><div class="stat-label">${a}</div><div class="stat-value">${b}</div><div class="stat-note">${d}</div></div>`).join('')}</div>`;
 h+=`<div class="grid-2"><section class="panel"><div class="panel-header"><div><h3>Daily observed spend</h3><p>Daily replay, compared with its own observed mean</p></div><span class="micro-badge">OBSERVED</span></div>${chart(r)}</section><section class="panel"><div class="panel-header"><div><h3>Deviation review</h3><p>Measured against a linear flight pacing baseline</p></div><span class="micro-badge amber">${r?.anomalies?.length||0} FLAGS</span></div><div class="insight-list">${r?.anomalies?.length?r.anomalies.map(a=>`<div class="insight-item"><div class="insight-icon ${a.kind==='overpacing'?'warn':''}">${a.kind==='overpacing'?'↑':'↓'}</div><div><b>${esc(channelNames[a.channel])} · ${esc(a.kind)}</b><p>${esc(a.evidence)}</p></div></div>`).join(''):'<div class="empty" style="padding:20px">No flagged differences.</div>'}</div></section></div>`;
 h+=`<div class="panel wide-panel"><div class="panel-header"><div><h3>Channel-by-channel observations</h3><p>Calculated using imported daily performance only</p></div><span class="micro-badge">OBSERVED ≠ PROJECTED</span></div><div class="table-wrap"><table class="data-table"><thead><tr><th>CHANNEL</th><th>SPEND</th><th>EXPECTED PACE</th><th>DELTA</th><th>IMPRESSIONS</th><th>CTR</th><th>CONVERSIONS</th><th>CPA</th><th>ROAS</th></tr></thead><tbody>${Object.entries(r?.channels||{}).map(([k,v])=>`<tr><td><i class="data-dot" style="background:${colors[k]}"></i><strong>${channelNames[k]}</strong></td><td>${USD2(v.spend_cents)}</td><td>${v.expected_spend_cents==null?'—':USD2(v.expected_spend_cents)}</td><td><span class="${v.delta_cents>0?'change-pos':v.delta_cents<0?'change-neg':''}">${v.delta_cents==null?'—':signed(v.delta_cents)}</span></td><td>${number(v.impressions)}</td><td>${v.ctr==null?'N/A':pct(v.ctr)}</td><td>${number(v.conversions)}</td><td>${v.cpa==null?'N/A':'$'+v.cpa.toFixed(2)}</td><td>${v.roas==null?'N/A':v.roas.toFixed(2)+'×'}</td></tr>`).join('')}</tbody></table></div></div>`;
 if(state.explanation){h+=`<section class="panel wide-panel"><div class="panel-header"><div><h3>Explanatory narrative</h3><p>${esc(state.explanation.label)}</p></div></div><p style="font-size:12px;line-height:1.8;color:#64758e">${esc(state.explanation.text)}</p><div class="micro-badge">${esc(state.explanation.mode==='bedrock'?'BEDROCK OUTPUT · UNVERIFIED':'DETERMINISTIC RULE SUMMARY')}</div></section>`}
 const source=c.performance_source;h+=notice(`<b>Evidence source:</b> ${esc(source?.name||'Not yet imported')} · ${source?.rows||0} daily records · ${esc(source?.demo?'SYNTHETIC DEMO data':'User-supplied data')}<br/><b>Limitations:</b> ${esc(r?.limitations||'No data to analyze.')}`,true);
 h+=`<input type="file" id="csvFile" accept=".csv,text/csv" hidden/>`;return h}
function optimization(c){let pending=c.recommendations||[];
 let h=header('DECISIONS / OPTIMIZATION','Optimize with accountability','Every suggested reallocation is grounded in observations and held for reviewer sign-off.',action('createOptimization','✧ Propose optimization','btn-primary',!['planner','admin'].includes(state.role)||!c.performance?.length));
 h+=`<div class="list-steps"><span class="step-chip done">✓ Validated plan</span><span class="step-chip ${c.performance?.length?'done':'current'}">${c.performance?.length?'✓':'2'} Observed performance</span><span class="step-chip ${pending.length?'done':'current'}">${pending.length?'✓':'3'} Draft recommendation</span><span class="step-chip current">4 Human review</span></div>`;
 if(!pending.length)return h+`<div class="panel"><div class="empty"><div class="empty-icon">⇄</div><h3>No optimization drafts yet</h3><p>Review your observed performance and generate a proposal. No changes will be applied until an authorized reviewer approves.</p>${action('createOptimizationEmpty','Propose optimization','btn-primary',!['planner','admin'].includes(state.role)||!c.performance?.length)}</div></div>`;
 h+=pending.slice().reverse().map(rec=>{const status=rec.status||'pending_review';const isPending=status==='pending_review';const stale=isPending&&rec.created_revision!==c.revision;
  return `<article class="approval-card"><div class="approval-head"><div><strong>Optimization proposal · ${esc(rec.id.slice(0,8).toUpperCase())}</strong><small>Created ${esc(rec.created_at)} · baseline plan v${rec.base_plan_version} · authored by ${esc(rec.author)}</small></div><span class="micro-badge ${status==='approved'?'teal':status==='rejected'?'amber':''}">${stale?'STALE':status.replace('_',' ').toUpperCase()}</span></div><div class="approval-body"><div class="table-wrap"><table class="data-table"><thead><tr><th>CHANNEL</th><th>CURRENT PLAN</th><th>PROPOSED</th><th>CHANGE</th><th>LOCKED SPEND</th></tr></thead><tbody>${Object.entries(rec.proposed_amounts).map(([k,v])=>`<tr><td><i class="data-dot" style="background:${colors[k]}"></i><strong>${channelNames[k]}</strong></td><td>${USD(rec.baseline_amounts[k])}</td><td><strong>${USD(v)}</strong></td><td><span class="${rec.shifts_cents[k]>=0?'change-pos':'change-neg'}">${signed(rec.shifts_cents[k])}</span></td><td>${USD(rec.locked_spent_cents[k])}</td></tr>`).join('')}</tbody></table></div><div class="explanation" style="margin-top:14px"><b>Why this proposal?</b><br/>${esc(rec.reason)}<br/><br/><b>Evidence</b><br/>${Object.entries(rec.evidence).map(([k,v])=>`<strong>${channelNames[k]}:</strong> ${esc(v)}`).join('<br/>')}<br/><br/><b>Limits</b><br/>${esc(rec.limitations)}</div></div><div class="approval-footer"><span class="metric-pills"><span class="metric-pill">Review status: <strong>${stale?'Stale draft':status.replace('_',' ')}</strong></span><span class="metric-pill">All adjustments: <strong>SIMULATION ONLY</strong></span></span>${isPending&&state.role==='reviewer'&&!stale?`<div class="approval-actions"><input class="reason-field" id="reason-${rec.id}" type="text" maxlength="450" placeholder="Reason for decision (min 5 chars)" aria-label="Decision reason"/><button class="btn btn-danger btn-small" data-decide="rejected" data-rec="${rec.id}">Reject</button><button class="btn btn-primary btn-small" data-decide="approved" data-rec="${rec.id}">Approve simulation</button></div>`:isPending?`<span style="font-size:11px;color:#8e9aaa">${stale?'Change detected — generate a new draft':state.role==='planner'?'Switch to Reviewer to make a decision':'Reviewer access required'}</span>`:`<span style="font-size:11px;color:#8390a4">${esc(rec.review_reason||'')} · ${esc(rec.reviewer||'')}</span>`}</div></article>`}).join('');
 h+=notice('<b>Approval control:</b> reviewers cannot approve their own proposals. A stale campaign revision invalidates an outstanding proposal. Approval updates the local simulation only.',true);
 return h}
function audit(c){let h=header('GOVERNANCE / AUDIT','Every decision has a trail','Trace campaign changes to actor, revision, evidence and timestamp.',action('exportJSON','↓ Export evidence','btn-outline',!c.plan));
 h+=`<div class="grid-2"><section class="panel"><div class="panel-header"><div><h3>Activity timeline</h3><p>Versioned decision history from persistent storage</p></div><span class="micro-badge">${c.audit.length} EVENTS</span></div>${c.audit.slice().reverse().map((e,i)=>`<div class="audit-event"><div class="timeline-dot">${i===0?'◈':'▤'}</div><div><b>${esc(e.action.replaceAll('_',' '))}</b><p>${esc(e.details)}</p><small>${esc(e.timestamp)} · ${esc(e.actor)} (${esc(e.role)}) · from revision ${e.revision_before}</small></div></div>`).join('')}</section><section class="panel"><div class="panel-header"><div><h3>Governance controls</h3><p>Checks enforced on the backend</p></div></div><div class="rule-card"><span>Workspace ownership</span><b>ENFORCED</b></div><div class="rule-card"><span>Role-based approvals</span><b>ENFORCED</b></div><div class="rule-card"><span>Author ≠ approver</span><b>ENFORCED</b></div><div class="rule-card"><span>Optimistic version lock</span><b>ENFORCED</b></div><div class="rule-card"><span>Live ad platform access</span><b>DISABLED</b></div><div class="rule-card"><span>Actual AI model integration</span><b>NOT CONFIGURED</b></div><div class="subtle-divider"></div><div class="explanation">Audit events are persisted with the campaign. This is a hackathon prototype; an enterprise deployment should use a separate append-only auditable store and retention policies.</div></section></div>`;
 return h}
function render(){const c=state.campaign;
 if(!state.token){renderEmptyLanding();return}
 if(!c){$('#mainContent').innerHTML=header('CAMPAIGNS','Start your first campaign','The workspace is ready for your approved brief.')+`<div class="panel">${noData()}</div>`;return}
 try{$('#mainContent').innerHTML=({overview:()=>overview(c,state.review),planning:()=>planning(c),performance:()=>performance(c,state.review),optimization:()=>optimization(c),audit:()=>audit(c)})[state.view]()}catch(e){console.error(e);$('#mainContent').innerHTML=`<div class="notice-bar warn">Unable to render this view. Reload to retry. ${esc(e.message)}</div>`}
}
async function mutate(path,opts={},go){if(state.loading)return;state.loading=true;try{const data=await api(path,opts);await refreshAll();if(go)switchView(go);return data}catch(e){toast(e.message,true)}finally{state.loading=false}}
function showBrief(){if(!['planner','admin'].includes(state.role)){toast('Planner access required',true);return}$('#briefOverlay').classList.remove('hidden')}
function hideBrief(){$('#briefOverlay').classList.add('hidden')}
function makeConstraints(){const base=[['search',20,42],['social',16,35],['ctv',12,28],['display',5,22],['audio',0,15]];
 $('#constraintFields').innerHTML=base.map(([k,min,max])=>`<div class="constraint-row" data-channel="${k}"><span><i class="data-dot" style="background:${colors[k]}"></i>${channelNames[k]}</span><input aria-label="${channelNames[k]} minimum percent" name="min-${k}" type="number" min="0" max="100" value="${min}" required/><input aria-label="${channelNames[k]} maximum percent" name="max-${k}" type="number" min="0" max="100" value="${max}" required/><input aria-label="${channelNames[k]} eligible" name="eligible-${k}" type="checkbox" checked/></div>`).join('');
}
async function submitBrief(ev){ev.preventDefault();if(state.loading)return;
 const fd=new FormData(ev.target);const constraints=Object.keys(channelNames).map(k=>({channel:k,min_pct:Number(fd.get('min-'+k)),max_pct:Number(fd.get('max-'+k)),eligible:!!fd.get('eligible-'+k)}));
 const body={name:String(fd.get('name')).trim(),client:String(fd.get('client')).trim(),market:String(fd.get('market')).trim(),audience:String(fd.get('audience')).trim(),objective:String(fd.get('objective')),
  start_date:String(fd.get('start_date')),end_date:String(fd.get('end_date')),currency:'USD',budget_cents:Math.round(Number(fd.get('budget'))*100),notes:String(fd.get('notes')||''),constraints};
 if(constraints.filter(c=>c.eligible).length===0){toast('At least one channel must be eligible',true);return}
 const el=$('#submitBrief');el.disabled=true;
 try{const d=await api('/api/campaigns',{method:'POST',body:JSON.stringify(body)});await api('/api/campaigns/'+d.id+'/plan',{method:'POST'});hideBrief();await refreshAll(d.id);switchView('planning');toast('Campaign created. Exact-budget plan generated and saved.')}catch(e){toast(e.message,true)}finally{el.disabled=false}
}
async function fileUpload(file){if(!file)return;if(file.size>1024*1024){toast('CSV must be 1 MB or smaller',true);return}
 const fd=new FormData();fd.append('file',file);
 await mutate('/api/campaigns/'+state.campaign.id+'/performance/csv',{method:'POST',body:fd},'performance');toast('CSV imported. This was a full performance replacement, not an additive import.')}
async function download(format){const id=state.campaign?.id;if(!id)return;
 try{const base=state.config?.apiBase||'';const resp=await fetch(base+'/api/campaigns/'+id+'/export?format='+format,{headers:{Authorization:`Bearer ${state.token}`}});if(!resp.ok){const body=await resp.json();throw Error(body.detail)}const blob=await resp.blob();const url=URL.createObjectURL(blob);const a=document.createElement('a');a.href=url;a.download=`MediaPilot-${state.campaign.name.replace(/[^a-z0-9]+/ig,'-')}.${format}`;document.body.append(a);a.click();a.remove();setTimeout(()=>URL.revokeObjectURL(url),1000);toast('Export generated from the current saved campaign')}catch(e){toast(e.message,true)}}
function wire(){makeConstraints();
 document.body.addEventListener('click',async e=>{
  const role=e.target.closest('[data-role]');if(role){await signin(role.dataset.role);return}
  const view=e.target.closest('[data-view]');if(view){switchView(view.dataset.view);return}
  const goto=e.target.closest('[data-goto]');if(goto){switchView(goto.dataset.goto);return}
  const camp=e.target.closest('[data-campaign]');if(camp){await loadCampaign(camp.dataset.campaign);return}
  if(e.target.closest('#newCampaign, #newCampaignEmpty, #newCampaignSide')){showBrief();return}
  if(e.target.closest('#closeBrief, #cancelBrief')){hideBrief();return}
  if(e.target.closest('#switchRole')){if(state.config?.mode==='aws'){state.token='';sessionStorage.removeItem('mp-token');state.campaign=null;openRoleModal()}else openRoleModal();return}
  if(e.target.closest('#awsLoginButton')){await awsLogin();return}
  if(e.target.closest('#viewPlanHero')){switchView('planning');return}
  if(e.target.closest('#generatePlan')){await mutate('/api/campaigns/'+state.campaign.id+'/plan',{method:'POST'},'planning');toast('Plan recomputed within all constraints');return}
  if(e.target.closest('#exportCSV')){await download('csv');return}
  if(e.target.closest('#exportJSON')){await download('json');return}
  if(e.target.closest('#importCSV')){$('#csvFile')?.click();return}
  if(e.target.closest('#explainPerformance')){try{state.explanation=await api('/api/campaigns/'+state.campaign.id+'/explanation');render();toast('Explanation generated with '+state.explanation.mode+' evidence')}catch(e){toast(e.message,true)}return}
  if(e.target.closest('#createOptimization, #createOptimizationEmpty')){const d=await mutate('/api/campaigns/'+state.campaign.id+'/optimize',{method:'POST'},'optimization');if(d)toast('Optimization draft created; awaiting independent reviewer');return}
  const decision=e.target.closest('[data-decide]');if(decision){const rec=decision.dataset.rec;const reason=$id('reason-'+rec)?.value?.trim()||'';if(reason.length<5){toast('Enter a decision reason of at least 5 characters',true);return}
   const expected=state.campaign.recommendations.find(x=>x.id===rec)?.created_revision;
   const d=await mutate(`/api/campaigns/${state.campaign.id}/recommendations/${rec}/decision`,{method:'POST',body:JSON.stringify({decision:decision.dataset.decide,expected_revision:expected,reason})},'optimization');if(d)toast('Decision recorded: '+decision.dataset.decide+' · simulation only');return}
  if(e.target.closest('#mobileMenu')){const menu=$('#sidebar');menu.classList.toggle('open');let backdrop=$('#mobileBackdrop');if(!backdrop){backdrop=document.createElement('div');backdrop.id='mobileBackdrop';backdrop.className='mobile-backdrop';document.body.appendChild(backdrop);backdrop.addEventListener('click',()=>{menu.classList.remove('open');backdrop.classList.remove('show')})}backdrop.classList.toggle('show',menu.classList.contains('open'));return}
  if(e.target.closest('#helpBtn')){toast('MediaPilot N1 · CH031. The local demo contains synthetic data, deterministic business rules and no live ad platform integrations.');return}
 });
 document.body.addEventListener('change',e=>{if(e.target.id==='csvFile'){fileUpload(e.target.files[0]);e.target.value=''}
  if(e.target.matches('[name^="eligible-"]')&&!e.target.checked){const k=e.target.name.replace('eligible-','');$(`[name="min-${k}"]`).value=0;$(`[name="max-${k}"]`).value=0}});
 $('#briefForm').addEventListener('submit',submitBrief);
 $('#briefOverlay').addEventListener('click',e=>{if(e.target.id==='briefOverlay')hideBrief()});
 document.addEventListener('keydown',e=>{if(e.key==='Escape'&&!$('#briefOverlay').classList.contains('hidden'))hideBrief()});
}
boot();
