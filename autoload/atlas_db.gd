extends Node

## Reads data/atlas/*.json and produces AtlasFrame objects by atlas name + frame name.

const META_ROOT := "res://data/atlas"

var _frames: Dictionary = {}     # atlas -> {frame name: frame data}
var _pages: Dictionary = {}      # atlas -> {page file name: res path}
var _textures: Dictionary = {}   # page file name -> Texture2D
var _cache: Dictionary = {}      # "atlas/frame_name" -> AtlasFrame

func _ready() -> void:
	for file in DirAccess.get_files_at(META_ROOT):
		if not file.ends_with(".json"):
			continue
		var atlas := file.get_basename()
		var data: Variant = JSON.parse_string(FileAccess.get_file_as_string(META_ROOT + "/" + file))
		if not data is Dictionary:
			push_error("AtlasDB: bad json " + file)
			continue
		var by_name := {}
		for f in data["frames"]:
			by_name[f["name"]] = f
		_frames[atlas] = by_name
		var pages := {}
		for p in data["pages"]:
			pages[p["name"]] = p["res_path"]
		_pages[atlas] = pages

func has_frame(atlas: String, frame_name: String) -> bool:
	return _frames.has(atlas) and _frames[atlas].has(frame_name)

func get_frame(atlas: String, frame_name: String) -> AtlasFrame:
	var key := atlas + "/" + frame_name
	if _cache.has(key):
		return _cache[key]
	if not has_frame(atlas, frame_name):
		push_error("AtlasDB: missing frame %s/%s" % [atlas, frame_name])
		return null

	var f: Dictionary = _frames[atlas][frame_name]
	var page: String = f["page"]
	var tex: Texture2D = _textures.get(page)
	if tex == null:
		tex = load(_pages[atlas][page])
		_textures[page] = tex

	var w := float(f["w"])
	var h := float(f["h"])
	var canvas := Vector2(f["source_w"], f["source_h"])

	var at := AtlasTexture.new()
	at.atlas = tex
	at.region = Rect2(f["x"], f["y"], w, h)
	# Restore the trimmed transparent borders: margin.position is the amount trimmed on the left/top,
	# margin.size is the total trimmed amount.
	at.margin = Rect2(f["offset_x"], f["offset_y"], canvas.x - w, canvas.y - h)
	at.filter_clip = true

	var out := AtlasFrame.new()
	out.texture = at
	out.size = canvas
	out.foot_offset = Vector2(0, -canvas.y / 2.0)
	_cache[key] = out
	return out

func get_animation_frames(atlas: String, names: Array) -> Array[AtlasFrame]:
	var out: Array[AtlasFrame] = []
	for n in names:
		var f := get_frame(atlas, n)
		if f != null:
			out.append(f)
	return out

## Assigns a frame to a node. TextureButton gets it as the normal state; TextureRect gets it directly;
## Sprite2D is aligned so the bottom-center of the canvas sits on the node origin (feet).
func apply_to(node: CanvasItem, atlas: String, frame_name: String) -> AtlasFrame:
	var f := get_frame(atlas, frame_name)
	if f == null:
		return null
	if node is TextureButton:
		node.texture_normal = f.texture
	elif node is TextureRect:
		node.texture = f.texture
	elif node is Sprite2D:
		node.texture = f.texture
		node.offset = f.foot_offset
	return f
