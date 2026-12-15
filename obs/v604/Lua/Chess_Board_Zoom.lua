-- Chess Potter .exe | V5.69 | Always-visible board zoom controller
-- Compatible with V5.60–V5.65 Universal Board Zoom and V5.67 renamed layouts. Remove older Board Zoom scripts before use.
local obs = obslua
-- Keep names unchanged so this script also works with an existing V5.60 collection.
local SOURCE = "V5.60 | UNIVERSAL BOARD CAPTURE - select window"
local FILTER = "V5.60 | Board crop and zoom"
local function find_capture()
 local src=obs.obs_get_source_by_name(SOURCE)
 if not src and obs.obs_get_source_by_uuid then src=obs.obs_get_source_by_uuid("1a7c4db0-b44b-569d-a517-cd47fcee40be") end
 return src
end
local sites = {"lichess", "lichess_broadcast", "chessable", "chesscom", "puzzle_rush", "custom"}
local labels = {lichess="Lichess Analysis", lichess_broadcast="Lichess Broadcast", chessable="Chessable", chesscom="Chess.com", puzzle_rush="Puzzle Rush (universal board)", custom="Custom / other app"}
-- Analysis and Chessable use screenshot estimates; Chess.com uses its PURE BOARD crop.
-- Broadcast uses the Lichess-only crop from V5.59 scene 38, no eval bar.
-- Keep the legacy lichess key for analysis to preserve V5.61 saved settings.
local factory = {
 lichess={left=29.9,top=13.0,right=68.4,bottom=84.3},
 lichess_broadcast={left=570/1920*100,top=143/1032*100,right=(1920-609)/1920*100,bottom=(1032-56)/1032*100},
 chessable={left=25.9,top=18.9,right=65.3,bottom=91.6},
 chesscom={left=19.0625,top=14.2442,right=59.8958,bottom=90.2132},
 puzzle_rush={left=29.895833333333332,top=12.984496124031008,right=68.38541666666667,bottom=84.30232558139535},
 custom={left=0,top=0,right=100,bottom=100}
}
local fields={"left","top","right","bottom","zoom","focus_x","focus_y","duration","detail_zoom","a_zoom","a_x","a_y","b_zoom","b_x","b_y"}
local saved_windows, auto_window = {}, false
local HIGHLIGHT = "V5.69 | Board square highlights"
local HIGHLIGHT_FILTER = "V5.69 | Synchronized highlight crop"
local hl={red="",yellow="",opacity=38,orientation="white",enabled=true}
local hl_cache={}
local hl_rect_signature,hl_rect_value,hl_rect_count=nil,"",0
local function read_highlights(s,partial)
 for _,k in ipairs({"red","yellow","orientation"}) do
  local key="hl_"..k
  if not partial or obs.obs_data_has_user_value(s,key) then hl[k]=obs.obs_data_get_string(s,key) or "" end
 end
 if hl.orientation~="black" then hl.orientation="white" end
 if not partial or obs.obs_data_has_user_value(s,"hl_opacity") then hl.opacity=math.max(5,math.min(90,obs.obs_data_get_int(s,"hl_opacity"))) end
 if not partial or obs.obs_data_has_user_value(s,"hl_enabled") then hl.enabled=obs.obs_data_get_bool(s,"hl_enabled") end
end
local function write_highlights(s)
 for _,k in ipairs({"red","yellow","orientation"}) do obs.obs_data_set_string(s,"hl_"..k,hl[k]) end
 obs.obs_data_set_int(s,"hl_opacity",hl.opacity);obs.obs_data_set_bool(s,"hl_enabled",hl.enabled)
end
local edges={"left","top","right","bottom"}
local apply_saved_window -- forward declaration
local raw_preview, auto_backup = false,false
local dirty_ms, edge_corrected, status_message = nil,false,"Select Check capture to see live dimensions."
local undo_views, undo_crops = {}, {}
local save_backup -- forward declaration for timer and portable hotkeys
local shared={fallback_w=1920,fallback_h=1032}
local profiles, cfg, active = {}, {}, "lichess"
local settings_ref, hotkeys = nil, {}
local current, origin, target, elapsed, last_pixels, last_size = nil,nil,nil,0,nil,nil
local last_filter_uuid, warned, last_tick_ns = nil,false,nil
local idle_ms, verify_ms = 1000,1000
local function reset_motion() current=nil; target=nil; last_pixels=nil;idle_ms=1000;verify_ms=1000 end
local function clamp(x,a,b) return math.max(a,math.min(b,x)) end
local function round(x) return math.floor(x+0.5) end
local function same(a,b)
 if not a or not b then return false end
 for i=1,4 do if math.abs(a[i]-b[i])>0.00001 then return false end end
 return true
end
local function copy(a) return {a[1],a[2],a[3],a[4]} end
local function default(site,k)
 if factory[site][k]~=nil then return factory[site][k] end
 if k=="zoom" or k=="b_zoom" then return 1 end
 if k=="detail_zoom" or k=="a_zoom" then return 2 end
 if k=="a_x" or k=="a_y" then return 100 end
 if k=="duration" then return 450 end
 return 0
end
local function pk(site,k) return site.."_"..k end
local function is_int(k) return k=="duration" or k=="fallback_w" or k=="fallback_h" end
local function put(s,k,v,kind)
 if kind=="int" then obs.obs_data_set_int(s,k,v) else obs.obs_data_set_double(s,k,v) end
end
local function get(s,k,kind)
 if kind=="int" then return obs.obs_data_get_int(s,k) else return obs.obs_data_get_double(s,k) end
end
local function typ(k) return is_int(k) and "int" or "double" end
local function sanitize(k,v)
 if type(v)~="number" or v~=v then return nil end
 if k=="zoom" or k=="a_zoom" or k=="b_zoom" then return clamp(v,1,4) end
 if k=="detail_zoom" then return clamp(v,1.05,4) end
 if k=="duration" then return round(clamp(v,0,1500)) end
 if k=="fallback_w" or k=="fallback_h" then return round(clamp(v,64,8192)) end
 if k=="left" or k=="top" then return clamp(v,0,99) end
 if k=="right" or k=="bottom" then return clamp(v,1,100) end
 return clamp(v,0,100)
end
local function normalize(p,old)
 local function pair(a,b)
  if p[b]-p[a]<1 then
   if old and p[a]~=old[a] and p[b]==old[b] then p[a]=math.max(0,p[b]-1)
   else p[b]=math.min(100,p[a]+1) end
  end
 end
 pair("left","right");pair("top","bottom")
end
local function mark_dirty() dirty_ms=0 end
local function wake() idle_ms=1000;verify_ms=1000 end
local function sync_cfg()
 cfg={}
 for _,k in ipairs(fields) do cfg[k]=profiles[active][k] end
 for k,v in pairs(shared) do cfg[k]=v end
end
local function read_settings(s)
 edge_corrected=false
 read_highlights(s,false)
 auto_window=obs.obs_data_get_bool(s,"auto_window")
 for _,site in ipairs(sites) do saved_windows[site]=obs.obs_data_get_string(s,pk(site,"window")) or "" end
 local selected=obs.obs_data_get_string(s,"site")
 active=factory[selected] and selected or "lichess"
 for _,site in ipairs(sites) do
  local old=profiles[site]; local p={}
  for _,k in ipairs(fields) do
   p[k]=sanitize(k,get(s,pk(site,k),typ(k))) or default(site,k)
  end
  normalize(p,old)
  if p.zoom>1.01 then p.detail_zoom=p.zoom end
  profiles[site]=p
  -- Reflect a corrected edge in the settings too, rather than silently cropping a different area.
  for _,k in ipairs({"left","top","right","bottom","detail_zoom"}) do
   if get(s,pk(site,k),typ(k))~=p[k] then
    if k~="detail_zoom" then edge_corrected=true end
    put(s,pk(site,k),p[k],typ(k))
   end
  end
 end
 for k in pairs(shared) do shared[k]=sanitize(k,get(s,k,"int")) or (k=="fallback_w" and 1920 or 1032) end
 raw_preview=obs.obs_data_get_bool(s,"raw_preview")
 auto_backup=obs.obs_data_get_bool(s,"auto_backup")
 sync_cfg()
end
local function persisted_signature()
 local a={active,tostring(auto_backup),tostring(auto_window),hl.red,hl.yellow,tostring(hl.opacity),hl.orientation,tostring(hl.enabled)}
 for _,site in ipairs(sites) do
  local w=saved_windows[site] or "";a[#a+1]=#w..":"..w
  for _,k in ipairs(fields) do a[#a+1]=tostring(profiles[site] and profiles[site][k]) end
 end
 for _,k in ipairs({"fallback_w","fallback_h"}) do a[#a+1]=tostring(shared[k]) end
 return table.concat(a,"|")
end
local function write_profiles(s)
 write_highlights(s)
 obs.obs_data_set_string(s,"site",active)
 obs.obs_data_set_bool(s,"auto_backup",auto_backup)
 obs.obs_data_set_bool(s,"auto_window",auto_window)
 for _,site in ipairs(sites) do obs.obs_data_set_string(s,pk(site,"window"),saved_windows[site] or "") end
 for _,site in ipairs(sites) do for _,k in ipairs(fields) do put(s,pk(site,k),profiles[site][k],typ(k)) end end
 for k,v in pairs(shared) do put(s,k,v,"int") end
end
local function set_value(k,v)
 v=sanitize(k,v); if v==nil then return end
 if profiles[active][k]==v then return end
 profiles[active][k]=v; cfg[k]=v;wake()
 if settings_ref then put(settings_ref,pk(active,k),v,typ(k)) end
 mark_dirty()
end
local function remember_view()
 undo_views[active]={cfg.zoom,cfg.focus_x,cfg.focus_y}
end
local function set_zoom(z)
 z=clamp(z,1,4)
 if z>1.01 then set_value("detail_zoom",z) end
 set_value("zoom",z)
end
local function set_view(z,x,y)
 set_zoom(z);set_value("focus_x",x);set_value("focus_y",y)
end
local function apply_view(z,x,y)
 remember_view();set_view(z,x,y)
end
local function recording_mode()
 if raw_preview then
  raw_preview=false
  if settings_ref then obs.obs_data_set_bool(settings_ref,"raw_preview",false) end
  reset_motion();wake()
 end
end
local function remember_crop()
 local p=profiles[active];undo_crops[active]={p.left,p.top,p.right,p.bottom}
end
local function undo_crop()
 recording_mode();local prior=undo_crops[active]
 if not prior then status_message="No crop edit to undo for this website.";return end
 remember_crop()
 for i,k in ipairs(edges) do set_value(k,prior[i]) end
 reset_motion();status_message="Previous crop restored for "..labels[active].."."
end
local function recall(slot)
 recording_mode();apply_view(cfg[slot.."_zoom"],cfg[slot.."_x"],cfg[slot.."_y"])
end
local function save_view(slot)
 recording_mode()
 set_value(slot.."_zoom",cfg.zoom);set_value(slot.."_x",cfg.focus_x);set_value(slot.."_y",cfg.focus_y)
 status_message="Saved view "..string.upper(slot).." for "..labels[active]
 obs.script_log(obs.LOG_INFO,status_message)
end
local function undo_view()
 recording_mode();local v=undo_views[active]
 if v then remember_view();set_view(v[1],v[2],v[3]) end
end
local function select_site(site)
 if not factory[site] then return end
 recording_mode()
 active=site; sync_cfg();raw_preview=false;wake()
 if settings_ref then obs.obs_data_set_string(settings_ref,"site",site);obs.obs_data_set_bool(settings_ref,"raw_preview",false);obs.obs_data_set_bool(settings_ref,"arm_reset",false);obs.obs_data_set_string(settings_ref,"window_choice","") end
 reset_motion();mark_dirty()
 if auto_window and apply_saved_window then apply_saved_window() end
end
local function preset(z) return function() recording_mode();remember_view();set_zoom(z);return true end end
local function toggle_view() recording_mode();remember_view();set_zoom(cfg.zoom>1.01 and 1 or cfg.detail_zoom) end
local function cut_full() recording_mode();remember_view();set_zoom(1);reset_motion() end
local function reset_crop()
 recording_mode();remember_crop()
 for _,k in ipairs({"left","top","right","bottom"}) do set_value(k,default(active,k)) end
 reset_motion();return true
end
local function reset_profile()
 recording_mode();remember_crop()
 for _,k in ipairs(fields) do set_value(k,default(active,k)) end
 undo_views[active]=nil;reset_motion();return true
end
local function remember_window()
 local src=find_capture()
 if not src then status_message="Capture source missing.";return end
 local data=obs.obs_source_get_settings(src)
 local w=obs.obs_data_get_string(data,"window") or ""
 obs.obs_data_release(data);obs.obs_source_release(src)
 if w=="" then status_message="Select a browser window in capture Properties first.";return end
 saved_windows[active]=w
 if settings_ref then obs.obs_data_set_string(settings_ref,pk(active,"window"),w) end
 mark_dirty();status_message="Window saved for "..labels[active].."."
end
apply_saved_window=function()
 local w=saved_windows[active] or ""
 if w=="" then status_message="No saved window for "..labels[active]..". Select it in source Properties.";return false end
 local src=find_capture()
 if not src then status_message="Capture source missing.";return false end
 local data=obs.obs_source_get_settings(src)
 if obs.obs_data_get_string(data,"window")~=w then
  obs.obs_data_set_string(data,"window",w);obs.obs_source_update(src,data);reset_motion()
 end
 obs.obs_data_release(data);obs.obs_source_release(src)
 status_message="Requested saved window for "..labels[active]..". Check preview; window titles can change."
 return true
end
local function forget_window()
 saved_windows[active]=""
 if settings_ref then obs.obs_data_set_string(settings_ref,pk(active,"window"),"") end
 mark_dirty();status_message="Saved window cleared (live capture unchanged)."
end
local function backup_path() return script_path().."Chess_Board_Zoom_Profiles.json" end
save_backup=function()
 local s=obs.obs_data_create(); write_profiles(s)
 obs.obs_data_set_int(s,"backup_schema",2)
 for k,id in pairs(hotkeys) do
  local a=obs.obs_hotkey_save(id);if a then obs.obs_data_set_array(s,"hk_"..k,a);obs.obs_data_array_release(a) end
 end
 local ok=false
 if obs.obs_data_save_json_safe then ok=obs.obs_data_save_json_safe(s,backup_path(),"tmp","bak")
 elseif obs.obs_data_save_json then ok=obs.obs_data_save_json(s,backup_path()) end
 obs.obs_data_release(s)
 dirty_ms=nil
 status_message=ok and "Portable backup saved." or "Backup failed: check folder permissions."
 obs.script_log(ok and obs.LOG_INFO or obs.LOG_WARNING,ok and ("Saved all board profiles: "..backup_path()) or "Could not save profile backup; use a writable script folder. OBS still stores script settings.")
 return ok
end
local function load_backup(quiet)
 local path,file
 for _,name in ipairs({"Chess_Board_Zoom_Profiles.json","Chess_V562_Saved_Profiles.json","Chess_V561_Saved_Profiles.json"}) do
  path=script_path()..name;file=io.open(path,"rb") or io.open(path..".bak","rb");if file then break end
 end
 if not file then if not quiet then status_message="No saved profile backup found.";obs.script_log(obs.LOG_WARNING,status_message) end; return false end
 file:close()
 if not obs.obs_data_create_from_json_file then return false end
 local s
 if obs.obs_data_create_from_json_file_safe then s=obs.obs_data_create_from_json_file_safe(path,"bak") else s=obs.obs_data_create_from_json_file(path) or obs.obs_data_create_from_json_file(path..".bak") end
 if not s then if not quiet then status_message="Could not read saved profile backup.";obs.script_log(obs.LOG_WARNING,status_message) end; return false end
 local recognized=false
 for _,site in ipairs(sites) do for _,k in ipairs(fields) do if obs.obs_data_has_user_value(s,pk(site,k)) then recognized=true;break end end end
 if not recognized then obs.obs_data_release(s);status_message="Backup contains no recognized board profiles; existing settings kept.";return false end
 recording_mode()
 -- Only import known numeric fields that actually exist in the backup.
 for _,site in ipairs(sites) do for _,k in ipairs(fields) do
  local name=pk(site,k)
  if obs.obs_data_has_user_value(s,name) then local v=sanitize(k,get(s,name,typ(k))); if v~=nil then profiles[site][k]=v end end
 end end
 for k in pairs(shared) do if obs.obs_data_has_user_value(s,k) then shared[k]=sanitize(k,get(s,k,"int")) or shared[k] end end
 for _,site in ipairs(sites) do local k=pk(site,"window");if obs.obs_data_has_user_value(s,k) then saved_windows[site]=obs.obs_data_get_string(s,k) end end
 if obs.obs_data_has_user_value(s,"auto_window") then auto_window=obs.obs_data_get_bool(s,"auto_window") end
 local chosen=obs.obs_data_get_string(s,"site")
 if factory[chosen] then active=chosen end
 for _,site in ipairs(sites) do
  normalize(profiles[site]);if profiles[site].zoom>1.01 then profiles[site].detail_zoom=profiles[site].zoom end
 end
 if obs.obs_data_has_user_value(s,"auto_backup") then auto_backup=obs.obs_data_get_bool(s,"auto_backup") end
 for k,id in pairs(hotkeys) do
  if obs.obs_data_has_user_value(s,"hk_"..k) then
   local a=obs.obs_data_get_array(s,"hk_"..k);if a then obs.obs_hotkey_load(id,a);obs.obs_data_array_release(a) end
  end
 end
 read_highlights(s,true)
 obs.obs_data_release(s); sync_cfg()
 if settings_ref then write_profiles(settings_ref) end
 raw_preview=false;if settings_ref then obs.obs_data_set_bool(settings_ref,"raw_preview",false) end
 undo_views={};undo_crops={};reset_motion();wake();dirty_ms=nil
 if auto_window and apply_saved_window then apply_saved_window() end
 status_message="Loaded "..path
 if not quiet then obs.script_log(obs.LOG_INFO,status_message) end
 return true
end
function script_description()
 return [[<h3>Chess Potter .exe | V5.69</h3><p>One page: website, zoom, horizontal and vertical focus, crop edges, titles and saved shots. All controls stay visible. Enter squares like g5 g6 in Board Highlights; choose orientation to match the browser. Yellow takes priority over red. Changes save to the selected website profile immediately. For calibration, choose Full board (1x), then adjust the four edges. Scroll down for backups. Record with the red Aitum Vertical button.</p>]]
end
function script_defaults(s)
 obs.obs_data_set_default_string(s,"site","lichess")
 obs.obs_data_set_default_string(s,"hl_red","");obs.obs_data_set_default_string(s,"hl_yellow","")
 obs.obs_data_set_default_string(s,"hl_orientation","white");obs.obs_data_set_default_int(s,"hl_opacity",38);obs.obs_data_set_default_bool(s,"hl_enabled",true)
 obs.obs_data_set_default_string(s,"anchor","manual")
 obs.obs_data_set_default_string(s,"window_choice","")
 obs.obs_data_set_default_bool(s,"raw_preview",false)
 obs.obs_data_set_default_bool(s,"auto_backup",false)
 obs.obs_data_set_default_bool(s,"auto_window",false)
 for _,site in ipairs(sites) do obs.obs_data_set_default_string(s,pk(site,"window"),"") end
 obs.obs_data_set_default_bool(s,"arm_reset",false)
 for _,site in ipairs(sites) do for _,k in ipairs(fields) do
  if is_int(k) then obs.obs_data_set_default_int(s,pk(site,k),default(site,k)) else obs.obs_data_set_default_double(s,pk(site,k),default(site,k)) end
 end end
 obs.obs_data_set_default_int(s,"fallback_w",1920);obs.obs_data_set_default_int(s,"fallback_h",1032)
end
function script_update(s)
 if settings_ref~=s then obs.obs_data_addref(s); if settings_ref then obs.obs_data_release(settings_ref) end;settings_ref=s end
 local prior,oldraw=active,raw_preview
 local old_view={cfg.zoom,cfg.focus_x,cfg.focus_y}
 local old_crop={cfg.left,cfg.top,cfg.right,cfg.bottom}
 local before=persisted_signature()
 read_settings(s)
 local view_changed=old_view[1] and (old_view[1]~=cfg.zoom or old_view[2]~=cfg.focus_x or old_view[3]~=cfg.focus_y)
 local crop_changed=old_crop[1] and (old_crop[1]~=cfg.left or old_crop[2]~=cfg.top or old_crop[3]~=cfg.right or old_crop[4]~=cfg.bottom)
 if prior~=active then
  obs.obs_data_set_bool(s,"arm_reset",false);obs.obs_data_set_string(s,"window_choice","")
  recording_mode()
  if auto_window and apply_saved_window then apply_saved_window() end
 else
  if view_changed then undo_views[active]=old_view end
  if crop_changed then undo_crops[active]=old_crop end
  if (view_changed or crop_changed) and raw_preview then recording_mode() end
 end
 if prior~=active or oldraw~=raw_preview or crop_changed then reset_motion() end
 wake();if before~=persisted_signature() then mark_dirty() end
end
local function capture_size(src)
 if obs.obs_source_get_base_width and obs.obs_source_get_base_height then
  local w,h=obs.obs_source_get_base_width(src),obs.obs_source_get_base_height(src)
  if w and h and w>=64 and h>=64 then return w,h,false end
  return nil,nil,false -- a real capture is not ready; don't guess and crop the wrong area
 end
 return cfg.fallback_w,cfg.fallback_h,true
end
local function check_capture()
 local src=find_capture()
 if not src then status_message="Universal capture source missing. Import scene collection V5.60 or later."
 else
  local w,h,fallback=capture_size(src)
  local f=obs.obs_source_get_filter_by_name(src,FILTER)
  if not f then status_message="Crop filter missing. Reimport the scene collection."
  elseif not w then status_message="Capture not ready. Open/maximize your browser and select it in source Properties."
  else
   local bw,bh=(cfg.right-cfg.left)*w/100,(cfg.bottom-cfg.top)*h/100
   status_message=string.format("%s | capture %d x %d%s | board %d x %d px | ratio %.3f",labels[active],w,h,fallback and " (fallback)" or "",round(bw),round(bh),bw/bh)
   if math.abs(bw/bh-1)>0.025 then status_message=status_message.." | adjust edges or use Square crop" end
   if obs.obs_source_enabled and not obs.obs_source_enabled(f) then status_message=status_message.." | crop filter disabled" end
  end
  if f then obs.obs_source_release(f) end;obs.obs_source_release(src)
 end
 obs.script_log(obs.LOG_INFO,status_message)
end
local function repair_filter()
 local src=find_capture();if not src then check_capture();return end
 local f=obs.obs_source_get_filter_by_name(src,FILTER)
 if f then
  if obs.obs_source_set_enabled then obs.obs_source_set_enabled(f,true) end
  obs.obs_source_release(f);reset_motion();wake();status_message="Crop reapplied; check live preview."
 else status_message="Crop filter missing. Import original collection or add named Crop/Pad filter." end
 obs.obs_source_release(src)
end
local function square_crop()
 local src=find_capture()
 if not src then check_capture();return end
 local w,h=capture_size(src);obs.obs_source_release(src)
 if not w then check_capture();return end
 recording_mode();remember_crop()
 local l,t,r,b=cfg.left*w/100,cfg.top*h/100,cfg.right*w/100,cfg.bottom*h/100
 local size=math.min(r-l,b-t)
 if size<math.max(w,h)/100 then status_message="Crop too small; expand edges before squaring.";return end
 local x,y=(l+r-size)/2,(t+b-size)/2
 set_value("left",100*x/w);set_value("right",100*(x+size)/w)
 set_value("top",100*y/h);set_value("bottom",100*(y+size)/h)
 reset_motion();check_capture()
end
local anchors={tl={0,0},tc={50,0},tr={100,0},ml={0,50},mc={50,50},mr={100,50},bl={0,100},bc={50,100},br={100,100}}
local SCENE="44 | SHORTS - UNIVERSAL BOARD ZOOM / 10 or 30-SECOND TIPS"
local title_scene = "04 | Shorts - Custom Title"
local plain_scene = "05 | Shorts - Facecam + Board (No Title)"
local scene_ids={ [title_scene]="5e13f1ac-7e16-4120-bee2-e3e7f8555896", [plain_scene]="3b16481d-a0a1-5753-99a0-4f4dbcdd1424", ["01 | Shorts - Board + Facecam"]="2fda0e53-caef-5a78-af61-39b1edf4319d",["02 | Shorts - Eval Bar"]="584f06b6-3208-5744-9da0-aacfbd195249",["03 | Shorts - Broadcast + Eval Bar"]="da31f7d8-d9d2-559e-a256-c1f7c05ab326" }
local function find_scene(name)
 local src=obs.obs_get_source_by_name(name)
 if not src and scene_ids[name] and obs.obs_get_source_by_uuid then src=obs.obs_get_source_by_uuid(scene_ids[name]) end
 return src
end
local BANNER5="V5.38 | GOLD KNIGHTS — 5-SECOND CHESS TIPS (embedded)"
local BANNER10="V5.43 | GOLD KNIGHTS — 10-SECOND CHESS TIPS (embedded)"
local BANNER30="V5.54 | GOLD KNIGHTS — 30-SECOND CHESS TIPS (embedded)"
local function set_banner(seconds)
 local count=0
 if obs.obs_scene_from_source and obs.obs_scene_find_source and obs.obs_sceneitem_set_visible then
  for _,name in ipairs({title_scene, "01 | Shorts - Board + Facecam", "02 | Shorts - Eval Bar", "03 | Shorts - Broadcast + Eval Bar",SCENE,SCENE.." [VERTICAL]","44 | SHORTS - UNIVERSAL BOARD ZOOM / 5, 10 or 30-SECOND TIPS [VERTICAL]","41 | SHORTS — EVAL BAR / 5, 10 or 30-SECOND TIPS [VERTICAL]","43 | SHORTS — BROADCAST + EVAL BAR / 5, 10 or 30-SECOND TIPS [VERTICAL]"}) do
   local src=find_scene(name)
   if src then
    local scene=obs.obs_scene_from_source(src)
    if scene then
     local five=obs.obs_scene_find_source(scene,BANNER5)
     local custom=obs.obs_scene_find_source(scene,"V5.38 | GOLD KNIGHTS — CUSTOM BANNER (embedded)")
     local ten=obs.obs_scene_find_source(scene,BANNER10)
     local thirty=obs.obs_scene_find_source(scene,BANNER30)
     -- Never hide the sole title if a scene is older or manually renamed.
     if ten and thirty and (seconds~=5 or five or custom) then
      if custom then obs.obs_sceneitem_set_visible(custom,seconds==5 and not five) end
      if five then obs.obs_sceneitem_set_visible(five,seconds==5) end
      obs.obs_sceneitem_set_visible(ten,seconds==10)
      obs.obs_sceneitem_set_visible(thirty,seconds==30)
      count=count+1
     end
    end
    obs.obs_source_release(src)
   end
  end
 end
 status_message=count>0 and ((seconds==5 and "Custom" or tostring(seconds).."-second").." title selected in "..count.." scene(s).") or "Title pair not found. Use 04 | Shorts - Custom Title or toggle sources manually."
 obs.script_log(count>0 and obs.LOG_INFO or obs.LOG_WARNING,status_message)
end
-- Only hide the duplicate per-site controls for inactive websites. The same controls
-- in the same order are always present, regardless of any other action or setting.
local function show_site(p,site)
 for _,id in ipairs(sites) do for _,k in ipairs(fields) do
  local prop=obs.obs_properties_get(p,pk(id,k));if prop then obs.obs_property_set_visible(prop,id==site) end
 end end
end
-- Populate from OBS's actual Window Capture property, not guessed window titles.
local function populate_windows(prop)
 if not (obs.obs_source_properties and obs.obs_property_list_clear and obs.obs_property_list_item_count and obs.obs_property_list_item_string and obs.obs_property_list_item_name and obs.obs_properties_destroy) then return false end
 obs.obs_property_list_clear(prop);obs.obs_property_list_add_string(prop,"Select a window...","")
 local src=find_capture();if not src then return false end
 local props=obs.obs_source_properties(src);local n=0
 if props then
  local wp=obs.obs_properties_get(props,"window")
  if wp then
   for i=0,obs.obs_property_list_item_count(wp)-1 do
    local v=obs.obs_property_list_item_string(wp,i);local label=obs.obs_property_list_item_name(wp,i)
    if v and v~="" and (not obs.obs_property_list_item_disabled or not obs.obs_property_list_item_disabled(wp,i)) then obs.obs_property_list_add_string(prop,label or v,v);n=n+1 end
   end
  end
  obs.obs_properties_destroy(props)
 end
 obs.obs_source_release(src);return n>0
end
local function use_window()
 local w=settings_ref and obs.obs_data_get_string(settings_ref,"window_choice") or ""
 if not w or w=="" then status_message="Select a window first, or use capture Properties.";return end
 local src=find_capture();if not src then status_message="Capture source missing.";return end;obs.obs_source_release(src)
 saved_windows[active]=w;obs.obs_data_set_string(settings_ref,pk(active,"window"),w);mark_dirty()
 if apply_saved_window() then status_message="Requested and remembered window for "..labels[active]..". Verify preview." end;wake()
end
local function refresh(p)
 show_site(p,active)
 if settings_ref then obs.obs_data_set_string(settings_ref,"status",status_message) end
 local prop=obs.obs_properties_get(p,"status");if prop and obs.obs_property_set_description then obs.obs_property_set_description(prop,status_message) end
 return true
end

-- Native OBS browser overlay: full raw capture size, then the SAME pixel crop
-- as the board. No file paths or web server. Reload only for annotation edits.
local function parse_squares(text)
 local result={};for token in string.lower(text or ""):gmatch("[^,%s;]+") do
  if token:match("^[a-h][1-8]$") then result[token]=true end
 end;return result
end
local function highlight_rects()
 local signature=table.concat({hl.red,hl.yellow,hl.orientation,hl.opacity},"|")
 if signature==hl_rect_signature then return hl_rect_value,hl_rect_count end
 local red,yellow=parse_squares(hl.red),parse_squares(hl.yellow)
 local out={};local n=0
 for rank=1,8 do for file=1,8 do
  local square=string.char(96+file)..rank
  local color=yellow[square] and "#ffd31a" or red[square] and "#ff2020" or nil
  if color then
   local x,y=file-1,8-rank
   if hl.orientation=="black" then x,y=7-x,7-y end
   out[#out+1]=string.format('<rect x="%d" y="%d" width="1" height="1" fill="%s" opacity="%.2f"/>',x,y,color,hl.opacity/100)
   n=n+1
  end
 end end
 hl_rect_signature=signature;hl_rect_value=table.concat(out);hl_rect_count=n
 return hl_rect_value,hl_rect_count
end
local alphabet="ABCDEFGHIJKLMNOPQRSTUVWXYZabcdefghijklmnopqrstuvwxyz0123456789+/"
local function base64(data)
 local out={}
 for i=1,#data,3 do
  local a,b,c=data:byte(i,i+2);b=b or 0;c=c or 0
  local v=a*65536+b*256+c
  local function ch(n)return alphabet:sub(n+1,n+1)end
  out[#out+1]=ch(math.floor(v/262144)%64)..ch(math.floor(v/4096)%64)..(i+1<=#data and ch(math.floor(v/64)%64) or "=")..(i+2<=#data and ch(v%64) or "=")
 end
 return table.concat(out)
end
local overlay_names={title_scene,plain_scene,"01 | Shorts - Board + Facecam"}
local function overlay_scene(name)
 local sc=find_scene(name)
 if not sc or not obs.obs_scene_from_source or not obs.obs_scene_find_source then if sc then obs.obs_source_release(sc) end;return nil end
 local scene=obs.obs_scene_from_source(sc)
 if not scene then obs.obs_source_release(sc);return nil end
 return sc,obs.obs_scene_find_source(scene,HIGHLIGHT),obs.obs_scene_find_source(scene,SOURCE)
end
local function hide_highlights()
 if hl_cache.visible==false then return end
 for _,name in ipairs(overlay_names) do
  local sc,item=overlay_scene(name)
  if item and obs.obs_sceneitem_visible(item) then obs.obs_sceneitem_set_visible(item,false) end
  if sc then obs.obs_source_release(sc) end
 end
 hl_cache.visible=false
end
local function set_highlight_visibility(item,visible)
 if not item then return end
 if obs.obs_sceneitem_visible then
  if obs.obs_sceneitem_visible(item)~=visible then obs.obs_sceneitem_set_visible(item,visible) end
 elseif hl_cache.visible~=visible then obs.obs_sceneitem_set_visible(item,visible) end
 hl_cache.visible=visible
end
local function sync_highlight_transform(item,board,name)
 hl_cache.transforms=hl_cache.transforms or {}
 local cache=hl_cache.transforms[name] or {}
 hl_cache.transforms[name]=cache
 -- Same pixel dimensions + crop = same scene transform. Also follow manual
 -- board resizing/moving. Old bindings fall back to the identical JSON transform.
 if not (obs.obs_transform_info and obs.obs_sceneitem_get_info and obs.obs_sceneitem_set_info) then return end
 local info=obs.obs_transform_info()
 local getinfo=obs.obs_sceneitem_get_info2 or obs.obs_sceneitem_get_info
 local setinfo=obs.obs_sceneitem_set_info2 or obs.obs_sceneitem_set_info
 getinfo(board,info)
 local _,cropbounds=pcall(function()return info.crop_to_bounds end)
 local sig=table.concat({info.pos.x,info.pos.y,info.rot,info.scale.x,info.scale.y,info.alignment,info.bounds_type,info.bounds_alignment,info.bounds.x,info.bounds.y,tostring(cropbounds)},"|")
 if sig~=cache.transform then setinfo(item,info);cache.transform=sig end
 if obs.obs_sceneitem_crop and obs.obs_sceneitem_get_crop and obs.obs_sceneitem_set_crop then
  local c=obs.obs_sceneitem_crop();obs.obs_sceneitem_get_crop(board,c)
  local cs=table.concat({c.left,c.top,c.right,c.bottom},"|")
  if cs~=cache.itemcrop then obs.obs_sceneitem_set_crop(item,c);cache.itemcrop=cs end
 end
end
local sync_overlay
local function sync_highlights(w,h,pixels,filter_enabled,verify)
 local rects,n=highlight_rects()
 if not hl.enabled or n==0 or raw_preview or not filter_enabled or not w or not h or not pixels then
  if hl_cache.visible~=false then hide_highlights() end
  return
 end
 for _,name in ipairs(overlay_names) do
  local sc,item,board=overlay_scene(name)
  if sc then
   sync_overlay(sc,item,board,name,w,h,pixels,verify,rects)
  end
 end
 -- Either scene may be hidden. Clear both on the next disable.
 hl_cache.visible=true
end
sync_overlay=function(sc,item,board,name,w,h,pixels,verify,rects)
 if not item or not board then if item then set_highlight_visibility(item,false) end;obs.obs_source_release(sc);hl_cache={};return end
 if obs.obs_sceneitem_visible and not obs.obs_sceneitem_visible(board) then set_highlight_visibility(item,false);obs.obs_source_release(sc);return end
 local src=obs.obs_sceneitem_get_source and obs.obs_sceneitem_get_source(item)
 -- obs_sceneitem_get_source is borrowed; don't release it.
 if not src then set_highlight_visibility(item,false);obs.obs_source_release(sc);return end
 local f=obs.obs_source_get_filter_by_name(src,HIGHLIGHT_FILTER)
 if not f then set_highlight_visibility(item,false);obs.obs_source_release(sc);hl_cache={};return end
 local l,t,r,b=cfg.left/100*w,cfg.top/100*h,cfg.right/100*w,cfg.bottom/100*h
 local sig=table.concat({w,h,l,t,r,b,rects},"|")
 local fid=obs.obs_source_get_uuid and obs.obs_source_get_uuid(f) or HIGHLIGHT_FILTER
 local sid=obs.obs_source_get_uuid and obs.obs_source_get_uuid(src) or HIGHLIGHT
 if hl_cache.source~=sid or hl_cache.filter~=fid then hl_cache={source=sid,filter=fid} end
 if sig~=hl_cache.content then
  -- nested SVG maps the exact calibrated rectangle into the raw capture.
  local html=string.format([[<!doctype html><html><head><meta charset="utf-8"><style>html,body{margin:0;width:100%%;height:100%%;overflow:hidden;background:transparent}svg{display:block}</style></head><body><svg xmlns="http://www.w3.org/2000/svg" width="100%%" height="100%%" viewBox="0 0 %d %d" preserveAspectRatio="none"><svg x="%.5f" y="%.5f" width="%.5f" height="%.5f" viewBox="0 0 8 8" preserveAspectRatio="none">%s</svg></svg></body></html>]],w,h,l,t,r-l,b-t,rects)
  local d=obs.obs_data_create();obs.obs_data_set_string(d,"url","data:text/html;base64,"..base64(html));obs.obs_data_set_int(d,"width",w);obs.obs_data_set_int(d,"height",h);obs.obs_source_update(src,d);obs.obs_data_release(d)
  hl_cache.content=sig;hl_cache.pixels=nil;hl_cache.transforms=nil
 end
 if verify and obs.obs_source_get_settings then
  local d=obs.obs_source_get_settings(f)
  if d then
   if obs.obs_data_get_bool(d,"relative") or obs.obs_data_get_int(d,"left")~=pixels[1] or obs.obs_data_get_int(d,"top")~=pixels[2] or obs.obs_data_get_int(d,"cx")~=pixels[3] or obs.obs_data_get_int(d,"cy")~=pixels[4] then hl_cache.pixels=nil end
   obs.obs_data_release(d)
  end
 end
 if not same(hl_cache.pixels,pixels) then
  local d=obs.obs_data_create();obs.obs_data_set_bool(d,"relative",false)
  obs.obs_data_set_int(d,"left",pixels[1]);obs.obs_data_set_int(d,"top",pixels[2]);obs.obs_data_set_int(d,"cx",pixels[3]);obs.obs_data_set_int(d,"cy",pixels[4]);obs.obs_data_set_int(d,"right",0);obs.obs_data_set_int(d,"bottom",0)
  obs.obs_source_update(f,d);obs.obs_data_release(d);hl_cache.pixels=copy(pixels)
 end
 if obs.obs_source_enabled and not obs.obs_source_enabled(f) and obs.obs_source_set_enabled then obs.obs_source_set_enabled(f,true) end
 sync_highlight_transform(item,board,name);set_highlight_visibility(item,true)
 obs.obs_source_release(f);obs.obs_source_release(sc)
end
local function highlight_changed()
 if settings_ref then write_highlights(settings_ref) end
 mark_dirty();wake()
end
local function clear_highlights() hl.red="";hl.yellow="";highlight_changed();hide_highlights() end
local function toggle_highlights() hl.enabled=not hl.enabled;highlight_changed();if not hl.enabled then hide_highlights() end end
local function example_highlights() hl.red="g5 g6";hl.yellow="h6";hl.orientation="white";hl.enabled=true;highlight_changed() end

function script_properties()
 local p=obs.obs_properties_create()
 local selector=obs.obs_properties_add_list(p,"site","Website / saved profile",obs.OBS_COMBO_TYPE_LIST,obs.OBS_COMBO_FORMAT_STRING)
 for _,site in ipairs(sites) do obs.obs_property_list_add_string(selector,labels[site],site) end
 obs.obs_property_set_modified_callback(selector,function(props,prop,s)
  local site=obs.obs_data_get_string(s,"site");show_site(props,factory[site] and site or "lichess");return true
 end)
 if obs.OBS_TEXT_INFO and obs.obs_properties_add_text then obs.obs_properties_add_text(p,"status","Status",obs.OBS_TEXT_INFO) end
 for _,site in ipairs(sites) do
  obs.obs_properties_add_float_slider(p,pk(site,"zoom"),"Zoom (1x full / 2x quarter)",1,4,0.05)
  obs.obs_properties_add_float_slider(p,pk(site,"focus_x"),"Move left / right (%)",0,100,1)
  obs.obs_properties_add_float_slider(p,pk(site,"focus_y"),"Move up / down (%)",0,100,1)
  obs.obs_properties_add_int_slider(p,pk(site,"duration"),"Transition (ms; 0 = cut)",0,1500,25)
 end
 -- Live, per-website crop edges: no draft, no mode switching, no Finish button.
 for _,site in ipairs(sites) do
  for _,edge in ipairs(edges) do
   local low=(edge=="right" or edge=="bottom") and 1 or 0
   obs.obs_properties_add_float_slider(p,pk(site,edge),"Board "..string.upper(edge).." edge (%)",low,low+99,0.05)
  end
 end
 obs.obs_properties_add_bool(p,"hl_enabled","Show square highlights")
 obs.obs_properties_add_text(p,"hl_red","RED squares (e.g. g5 g6)",obs.OBS_TEXT_DEFAULT)
 obs.obs_properties_add_text(p,"hl_yellow","YELLOW squares (e.g. h6)",obs.OBS_TEXT_DEFAULT)
 obs.obs_properties_add_int_slider(p,"hl_opacity","Highlight opacity (%)",5,90,1)
 local orientation=obs.obs_properties_add_list(p,"hl_orientation","Board orientation",obs.OBS_COMBO_TYPE_LIST,obs.OBS_COMBO_FORMAT_STRING)
 obs.obs_property_list_add_string(orientation,"White at bottom","white");obs.obs_property_list_add_string(orientation,"Black at bottom","black")
 obs.obs_properties_add_button(p,"hl_example","Trapped king example: red g5 g6 / yellow h6",function(props) example_highlights();return refresh(props) end)
 obs.obs_properties_add_button(p,"hl_toggle","Show / hide highlights (keep squares)",function(props) toggle_highlights();return refresh(props) end)
 obs.obs_properties_add_button(p,"hl_clear","Clear all square highlights",function(props) clear_highlights();return refresh(props) end)
 obs.obs_properties_add_bool(p,"raw_preview","Temporarily show entire window (preview only)")
 obs.obs_properties_add_button(p,"square","Square crop (trim around center)",function(props) square_crop();return refresh(props) end)
 obs.obs_properties_add_button(p,"undo_crop","Undo / swap previous crop",function(props) undo_crop();return refresh(props) end)
 obs.obs_properties_add_button(p,"reset_crop","Reset crop only (keep saved views)",function(props) reset_crop();return refresh(props) end)
 obs.obs_properties_add_button(p,"prepare_take","Prepare next take (recall A + saved window)",function(props) local requested=false;if (saved_windows[active] or "")~="" then requested=apply_saved_window() end;recall("a");status_message=requested and "Opening shot A recalled; window requested. Check preview before recording." or "Opening shot A recalled; select or verify capture window before recording.";return refresh(props) end)
 obs.obs_properties_add_button(p,"apply_window","Use saved browser window",function(props) apply_saved_window();return refresh(props) end)
 obs.obs_properties_add_button(p,"banner5","Title: Custom (legacy 5s)",function(props) set_banner(5);return refresh(props) end)
 obs.obs_properties_add_button(p,"banner10","Title: 10 seconds",function(props) set_banner(10);return refresh(props) end)
 obs.obs_properties_add_button(p,"banner30","Title: 30 seconds",function(props) set_banner(30);return refresh(props) end)
 obs.obs_properties_add_button(p,"full","FULL BOARD / Reveal (1x)",preset(1))
 obs.obs_properties_add_button(p,"cut_full","Instant full board (no animation)",function(props) cut_full();return refresh(props) end)
 obs.obs_properties_add_button(p,"quarter","QUARTER BOARD (2x)",preset(2))
 obs.obs_properties_add_button(p,"tight","TIGHT DETAIL (4x)",preset(4))
 obs.obs_properties_add_button(p,"toggle","TOGGLE full / last detail",function() toggle_view();return true end)
 local anchor=obs.obs_properties_add_list(p,"anchor","Jump focus to",obs.OBS_COMBO_TYPE_LIST,obs.OBS_COMBO_FORMAT_STRING)
 for _,v in ipairs({{"Choose a region...","manual"},{"Top left","tl"},{"Top center","tc"},{"Top right","tr"},{"Middle left","ml"},{"Center","mc"},{"Middle right","mr"},{"Bottom left","bl"},{"Bottom center","bc"},{"Bottom right","br"}}) do obs.obs_property_list_add_string(anchor,v[1],v[2]) end
 obs.obs_property_set_modified_callback(anchor,function(props,prop,s)
  local a=anchors[obs.obs_data_get_string(s,"anchor")];if not a then return false end
  recording_mode();remember_view();set_value("focus_x",a[1]);set_value("focus_y",a[2]);obs.obs_data_set_string(s,"anchor","manual");return true
 end)
 obs.obs_properties_add_button(p,"a_recall","A - Opening shot",function() recall("a");return true end)
 obs.obs_properties_add_button(p,"b_recall","B - Reveal shot",function() recall("b");return true end)
 obs.obs_properties_add_button(p,"a_save","Save current view as A",function(props) save_view("a");return refresh(props) end)
 obs.obs_properties_add_button(p,"b_save","Save current view as B",function(props) save_view("b");return refresh(props) end)
 obs.obs_properties_add_button(p,"undo","Undo / swap previous button or hotkey view",function() undo_view();return true end)
 local windows=obs.obs_properties_add_list(p,"window_choice","Capture window",obs.OBS_COMBO_TYPE_LIST,obs.OBS_COMBO_FORMAT_STRING)
 if not populate_windows(windows) then obs.obs_property_list_add_string(windows,"Use capture Properties if list unavailable", "") end
 obs.obs_properties_add_button(p,"refresh_windows","Refresh available windows",function(props) local prop=obs.obs_properties_get(props,"window_choice");if settings_ref then obs.obs_data_set_string(settings_ref,"window_choice","") end;if populate_windows(prop) then status_message="Window list refreshed." else status_message="Window list unavailable; use source Properties." end;return refresh(props) end)
 obs.obs_properties_add_button(p,"use_window","Use selected window and remember",function(props) use_window();return refresh(props) end)
 obs.obs_properties_add_button(p,"remember_window","Remember selected browser window for this website",function(props) remember_window();return refresh(props) end)
 obs.obs_properties_add_bool(p,"auto_window","Automatically request saved window when switching website")
 obs.obs_properties_add_button(p,"forget_window","Forget saved window for this website",function(props) forget_window();return refresh(props) end)
 obs.obs_properties_add_bool(p,"arm_reset","Allow reset of active profile and both saved views")
 obs.obs_properties_add_button(p,"reset","Reset active profile INCLUDING saved views",function(props)
  if settings_ref and obs.obs_data_get_bool(settings_ref,"arm_reset") then
   reset_profile();obs.obs_data_set_bool(settings_ref,"arm_reset",false);status_message="Active profile reset."
  else status_message="Enable Allow reset first to confirm." end
  return refresh(props)
 end)
 obs.obs_properties_add_button(p,"save_profiles","SAVE portable backup",function(props) save_backup();return refresh(props) end)
 obs.obs_properties_add_button(p,"load_profiles","LOAD portable backup",function(props) load_backup(false);return refresh(props) end)
 obs.obs_properties_add_bool(p,"auto_backup","Auto-save portable backup after edits (optional)")
 obs.obs_properties_add_int(p,"fallback_w","Capture width fallback (px)",64,8192,1);obs.obs_properties_add_int(p,"fallback_h","Capture height fallback (px)",64,8192,1)
 obs.obs_properties_add_button(p,"repair","Re-enable and reapply crop filter",function(props) repair_filter();return refresh(props) end)
 obs.obs_properties_add_button(p,"check","Check capture / refresh status",function(props) check_capture();return refresh(props) end)
 if settings_ref then obs.obs_data_set_string(settings_ref,"status",status_message) end
 show_site(p,active)
 return p
end
-- Zoom is inside the calibrated rectangle, not a second crop on top of a crop.
-- At 2x, each dimension is exactly halved. Focus slides over the available pan range.
local function desired(w,h)
  if raw_preview then return {0,0,w,h} end
  local l=clamp(cfg.left/100,0,0.99)
  local t=clamp(cfg.top/100,0,0.99)
  local r=clamp(cfg.right/100,l+0.01,1)
  local b=clamp(cfg.bottom/100,t+0.01,1)
  local z=clamp(cfg.zoom,1,4)
  local bw,bh=(r-l)*w,(b-t)*h
  local vw,vh=bw/z,bh/z
  local x=l*w+(bw-vw)*clamp(cfg.focus_x/100,0,1)
  local y=t*h+(bh-vh)*clamp(cfg.focus_y/100,0,1)
  return {x,y,vw,vh}
end
local function update_filter()
  local dt=16
  if obs.os_gettime_ns then
    local now=obs.os_gettime_ns()
    if last_tick_ns then dt=clamp((now-last_tick_ns)/1000000,1,100) end
    last_tick_ns=now
  end
  if dirty_ms~=nil and auto_backup then
    dirty_ms=dirty_ms+dt;if dirty_ms>=2000 then save_backup() end
  end
  idle_ms=idle_ms+dt;verify_ms=verify_ms+dt
  if (not current or (target and same(current,target))) and idle_ms<200 then return end
  idle_ms=0
  local src=find_capture()
  if not src then hide_highlights();current=nil; target=nil; last_pixels=nil; last_filter_uuid=nil; return end
  local w,h=capture_size(src)
  if not w then hide_highlights();reset_motion();idle_ms=0;obs.obs_source_release(src);return end
  local f=obs.obs_source_get_filter_by_name(src,FILTER)
  if not f then
    -- JSON includes this filter; don't add unexpected filters to arbitrary sources.
    if not warned then obs.script_log(obs.LOG_WARNING,"V5.69 crop filter missing; reimport collection or add Crop/Pad with exact filter name."); warned=true end
    hide_highlights();obs.obs_source_release(src); current=nil; target=nil; last_pixels=nil; last_filter_uuid=nil; return
  end
  warned=false
  local fid=obs.obs_source_get_uuid and obs.obs_source_get_uuid(f) or FILTER
  local new_target=desired(w,h)
  local size=tostring(w).."x"..tostring(h)
  if not current or last_size~=size or last_filter_uuid~=fid then
    current=copy(new_target); origin=copy(new_target); target=copy(new_target); elapsed=0; last_pixels=nil
    last_size=size; last_filter_uuid=fid
  elseif not same(target,new_target) then
    origin=copy(current); target=copy(new_target); elapsed=0
  end
  if not same(current,target) then
    elapsed=elapsed+dt
    local u=(cfg.duration<=0) and 1 or clamp(elapsed/cfg.duration,0,1)
    local ease=u*u*(3-2*u)
    for i=1,4 do current[i]=origin[i]+(target[i]-origin[i])*ease end
    if u>=1 then current=copy(target) end
  end
  local x=clamp(round(current[1]),0,w-2)
  local y=clamp(round(current[2]),0,h-2)
  local cw=clamp(round(current[3]),2,w-x)
  local ch=clamp(round(current[4]),2,h-y)
  local pixels={x,y,cw,ch}
  local verify=verify_ms>=400
  if verify then
   verify_ms=0
   if obs.obs_source_get_settings then
    local fs=obs.obs_source_get_settings(f)
    if fs then
     if obs.obs_data_get_bool(fs,"relative") or obs.obs_data_get_int(fs,"left")~=x or obs.obs_data_get_int(fs,"top")~=y or obs.obs_data_get_int(fs,"cx")~=cw or obs.obs_data_get_int(fs,"cy")~=ch then last_pixels=nil end
     obs.obs_data_release(fs)
    end
   end
  end
  if not same(last_pixels,pixels) then
    local s=obs.obs_data_create()
    obs.obs_data_set_bool(s,"relative",false)
    obs.obs_data_set_int(s,"left",x); obs.obs_data_set_int(s,"top",y)
    obs.obs_data_set_int(s,"cx",cw); obs.obs_data_set_int(s,"cy",ch)
    obs.obs_data_set_int(s,"right",0); obs.obs_data_set_int(s,"bottom",0)
    obs.obs_source_update(f,s); obs.obs_data_release(s)
    last_pixels=pixels
  end
  -- Guard overlay failures independently so the original zoom controller remains usable.
  local ok,err=pcall(sync_highlights,w,h,pixels,not obs.obs_source_enabled or obs.obs_source_enabled(f),verify)
  if not ok then
   pcall(hide_highlights)
   if not hl_cache.error then obs.script_log(obs.LOG_WARNING,"Highlight overlay: "..tostring(err)) end
   hl_cache.error=true
  end
  obs.obs_source_release(f); obs.obs_source_release(src)
end
local function bind(s,key,label,fn)
  local id=obs.obs_hotkey_register_frontend("cp_board_zoom_"..key,"CP Board Zoom: "..label,function(pressed) if pressed then fn() end end)
  hotkeys[key]=id
  local a=obs.obs_data_get_array(s,"hk_"..key)
  if a then obs.obs_hotkey_load(id,a); obs.obs_data_array_release(a) end
end
function script_load(s)
 local fresh=not obs.obs_data_has_user_value(s,"site")
 obs.obs_data_set_bool(s,"raw_preview",false);obs.obs_data_set_bool(s,"arm_reset",false);obs.obs_data_set_string(s,"anchor","manual")
 script_update(s)
 bind(s,"full","Full board (1x)",function() preset(1)() end)
 bind(s,"cut_full","Instant full board (no animation)",cut_full)
 bind(s,"quarter","Quarter board (2x)",function() preset(2)() end)
 bind(s,"toggle","Toggle full / last detail",toggle_view)
 bind(s,"in","Zoom in",function() recording_mode();remember_view();set_zoom(cfg.zoom+0.25) end)
 bind(s,"out","Zoom out",function() recording_mode();remember_view();set_zoom(cfg.zoom-0.25) end)
 bind(s,"left","Pan left",function() recording_mode();remember_view();set_value("focus_x",cfg.focus_x-10) end)
 bind(s,"right","Pan right",function() recording_mode();remember_view();set_value("focus_x",cfg.focus_x+10) end)
 bind(s,"up","Pan up",function() recording_mode();remember_view();set_value("focus_y",cfg.focus_y-10) end)
 bind(s,"down","Pan down",function() recording_mode();remember_view();set_value("focus_y",cfg.focus_y+10) end)
 bind(s,"recall_a","Recall view A",function() recall("a") end)
 bind(s,"recall_b","Recall view B",function() recall("b") end)
 bind(s,"undo","Undo / swap last view",undo_view)
 bind(s,"banner5","Use custom title (legacy 5s)",function() set_banner(5) end)
 bind(s,"banner10","Use 10-second title",function() set_banner(10) end)
 bind(s,"banner30","Use 30-second title",function() set_banner(30) end)
 for _,site in ipairs(sites) do local id=site;bind(s,"site_"..id,"Select "..labels[id],function() recording_mode();select_site(id) end) end
 bind(s,"highlight_toggle","Show / hide square highlights",toggle_highlights)
 bind(s,"highlight_clear","Clear square highlights",clear_highlights)
 if fresh then load_backup(true) end
 dirty_ms=nil;wake()
 obs.timer_add(update_filter,16)
end
function script_save(s)
  write_profiles(s)
  for k,id in pairs(hotkeys) do
    local a=obs.obs_hotkey_save(id); if a then obs.obs_data_set_array(s,"hk_"..k,a); obs.obs_data_array_release(a) end
  end
end
function script_unload()
  obs.timer_remove(update_filter)
  if raw_preview then recording_mode();update_filter() end
  hide_highlights()
  if auto_backup and dirty_ms~=nil then save_backup() end
  if settings_ref then obs.obs_data_release(settings_ref); settings_ref=nil end
end
