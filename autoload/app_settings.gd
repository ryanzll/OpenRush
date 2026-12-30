extends Node

class Stage:
	var index: int = 0
	var star: int = 0

	func to_dict() -> Dictionary:
		return {
			"index": index,
			"star": star
		}

	static func from_dict(dict: Dictionary) -> Stage:
		var stage := Stage.new()
		stage.index = int(dict.get("index", 0))
		stage.star = int(dict.get("star", 0))
		return stage

class Slot:
	var index: int = 0
	var star: int = 0
	var iron: int = 0
	var heroic:int = 0
	var stages:Array = []
	
	func reset() -> void:
		star = 0
		iron = 0
		heroic = 0
		stages.clear()

	func to_dict() -> Dictionary:
		var stage_dict_array:Array = []
		for stage in stages:
			stage_dict_array.append(stage.to_dict())
		var dict:Dictionary = {
			"index": index,
			"star": star,
			"iron": iron,
			"heroic": heroic,
			"stages": stage_dict_array
		}
		
		return dict
	
	func from_dict(dict:Dictionary) -> bool:
		if dict.has("index"):
			index = int(dict["index"])
		else:
			return false
		
		if dict.has("star"):
			star = int(dict["star"])
		else:
			return false
			
		if dict.has("iron"):
			iron = int(dict["iron"])
		else:
			return false
			
		if dict.has("heroic"):
			heroic = int(dict["heroic"])
		else:
			return false

		# 旧存档没有 stages 字段，按空数组处理以保持兼容
		stages = []
		if dict.has("stages") and dict["stages"] is Array:
			for stage_dict in dict["stages"]:
				if stage_dict is Dictionary:
					stages.append(Stage.from_dict(stage_dict))
		return true

var _slots: Array[Slot] = []
var FILE_PATH : String = "user://app_settings.json" 
# Called when the node enters the scene tree for the first time.
func _ready() -> void:
	load_local()

func load_local() -> bool:
	var content:String = JsonFileUtil.load(FILE_PATH)
	if content == null or content.is_empty():
		return false
	var slot_dict_array:Array = JSON.parse_string(content)
	_slots.clear()
	for slot_dict in slot_dict_array:
		var slot = Slot.new()
		slot.from_dict(slot_dict)
		_slots.append(slot)
	return true

func save_local() -> bool:
	var slot_dict_array:Array = []
	for slot in _slots:
		slot_dict_array.append(slot.to_dict())
	var content:String = JSON.stringify(slot_dict_array, "\t")
	return JsonFileUtil.save(FILE_PATH, content)

func get_slots() -> Array[Slot]:
	return _slots
	
func get_total_star_count() -> int: 
	return 110
