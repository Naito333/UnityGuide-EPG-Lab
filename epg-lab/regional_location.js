// Local ZIP matching only. No location is transmitted by this component.
function installRegionalLocation(data, region, scope, refresh) {
 const box=document.createElement('section'); box.style.display='block';
 const label=document.createElement('label'); label.textContent='Correct location using ZIP code: ';
 const input=document.createElement('input'); input.type='text'; input.inputMode='numeric'; input.maxLength=5; input.autocomplete='postal-code'; label.append(input);
 const button=document.createElement('button'); button.textContent='Apply ZIP';
 const notice=document.createElement('p'); notice.textContent='UnityGuide displays programming for your selected location. If your ZIP code differs from your actual location, your provider may offer different channels or programming. UnityGuide does not control station programming or geographic restrictions.';
 const status=document.createElement('p'); status.setAttribute('role','status');
 box.append(label,button,notice,status); region.closest('header').before(box);
 if(!region.value){scope.value='mixed';scope.dispatchEvent(new Event('change'));}
 const registry=data.locationRegistry;
 if(!registry || registry.schema!==1){input.disabled=button.disabled=true;status.textContent='ZIP matching is not available in this snapshot.';return;}
 function apply(){const zip=input.value.trim();if(!/^[0-9]{5}$/.test(zip)){status.textContent='Enter a five-digit ZIP code.';return;}
 const match=Object.hasOwn(registry.zips,zip)?registry.zips[zip]:null;
 if(!match||match.status!=='matched'||match.markets.length!==1){status.textContent=match?.status==='ambiguous'?'ZIP crosses television markets; no automatic assignment made.':'ZIP not mapped; existing location retained.';return;}
 const market=match.markets[0];if(!Array.from(region.options).some(o=>o.value===market)){status.textContent='Market unavailable in this snapshot.';return;}
 region.value=market;scope.value='mixed';region.dispatchEvent(new Event('change'));scope.dispatchEvent(new Event('change'));status.textContent='Selected market: '+market;
 }
 button.addEventListener('click',apply);input.addEventListener('keydown',e=>{if(e.key==='Enter')apply()});
}
