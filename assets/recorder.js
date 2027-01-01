const stages = [...document.querySelectorAll('.stage')];
const links = stages.map(stage => document.getElementById(stage.getAttribute('aria-labelledby')));
const nav = links[0].parentNode;
nav.setAttribute('role','tablist');
nav.setAttribute('aria-label','Engineering stages');
function select(i) {
  if(i < 0) return;
  stages.forEach((stage,j) => {
    stage.hidden = i !== j;
    links[j].setAttribute('aria-selected',String(j === i));
    links[j].tabIndex = j === i ? 0 : -1;
  });
}
function fromHash(){
  return stages.findIndex(stage => '#'+stage.id === location.hash);
}
function reveal(i){
  select(i);
  links[i].focus({preventScroll:true});
  history.replaceState(null,'','#'+stages[i].id);
  if (nav.getBoundingClientRect().top < -10) nav.scrollIntoView({block:'start'});
}
function orientation(){
  nav.setAttribute('aria-orientation',matchMedia('(max-width: 900px)').matches ? 'horizontal' : 'vertical');
}
orientation();
window.addEventListener('resize',orientation);
links.forEach((link,i) => {
  link.setAttribute('role','tab');
  link.setAttribute('aria-controls',stages[i].id);
  stages[i].setAttribute('role','tabpanel');
  stages[i].tabIndex=0;
  link.addEventListener('click',e => {
    if(e.metaKey || e.ctrlKey || e.shiftKey) return;
    e.preventDefault();
    reveal(i);
  });
  link.addEventListener('keydown',e => {
    const keys={Home:0,End:links.length-1,ArrowRight:i+1,ArrowDown:i+1,ArrowLeft:i-1,ArrowUp:i-1,' ':i};
    if(!Object.hasOwn(keys,e.key)) return;
    e.preventDefault();
    reveal((keys[e.key]+links.length)%links.length);
  });
});
select(Math.max(0,fromHash()));
window.addEventListener('hashchange',()=>select(fromHash()));
const videos=[...document.querySelectorAll('video')];
for (const video of videos) {
  video.addEventListener('play',()=> videos.forEach(other=>{if(other!==video)other.pause()}));
}
for(const link of document.querySelectorAll('[data-play]')){
  link.addEventListener('click',e=>{
    if(e.ctrlKey||e.metaKey||e.shiftKey)return;
    e.preventDefault();
    const section=document.getElementById(link.dataset.play);
    const video=section.querySelector('video');
    section.scrollIntoView({block:'center'});
    video.focus({preventScroll:true});
    video.play().catch(()=>{});
  });
}
