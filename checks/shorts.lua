-- Exercise the current Shorts names with the OBS calls used by the zoom script.
local title, plain = "04 | Shorts - Custom Title", "05 | Shorts - Facecam + Board (No Title)"
local scenes = {}
local function noop() end
local function identity(x) return x end
for _,name in ipairs({title,plain}) do
  scenes[name]={
    ["V5.69 | Board square highlights"]={visible=false},
    ["V5.60 | UNIVERSAL BOARD CAPTURE - select window"]={visible=true}
  }
end
local banners={"V5.38 | GOLD KNIGHTS — CUSTOM BANNER (embedded)",
               "V5.43 | GOLD KNIGHTS — 10-SECOND CHESS TIPS (embedded)",
               "V5.54 | GOLD KNIGHTS — 30-SECOND CHESS TIPS (embedded)"}
for _,name in ipairs(banners) do scenes[title][name]={visible=true} end
local updates=0
obslua={
  obs_get_source_by_name=function(n) return scenes[n] end,
  obs_scene_from_source=identity, obs_scene_find_source=function(s,n) return s[n] end,
  obs_sceneitem_visible=function(i) return i.visible end,
  obs_sceneitem_set_visible=function(i,v) i.visible=v end,
  obs_sceneitem_get_source=identity, obs_source_get_filter_by_name=identity,
  obs_data_create=function() return {} end,obs_data_set_string=noop,obs_data_set_int=noop,
  obs_data_set_bool=noop,obs_source_update=function() updates=updates+1 end,
  obs_data_release=noop,obs_source_release=noop,script_log=noop
}
local f=assert(io.open("obs/v604/Lua/Chess_Board_Zoom.lua"))
local code=f:read("*a")
f:close()
local banner,highlight,colors,config=assert((loadstring or load)(code.."\nreturn set_banner,sync_highlights,hl,cfg"))()
for i,sec in ipairs({5,10,30}) do
  banner(sec)
  for j,name in ipairs(banners) do assert(scenes[title][name].visible==(i==j)) end
end
config.left,config.right,config.top,config.bottom=0,100,0,100
for _,enabled in ipairs({true,true,false}) do
  colors.red=enabled and "a1" or ""
  highlight(800,800,{0,0,800,800},true,false)
  for _,s in pairs(scenes) do assert(s["V5.69 | Board square highlights"].visible==enabled) end
end
assert(updates==2)
print("Shorts titles, highlights and shared source update checks passed")
