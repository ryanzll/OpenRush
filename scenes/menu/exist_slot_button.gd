extends TextureButton

var _slot_index: int
var _is_empty: bool
var _star: int
var _total_star: int
var _iron: int
var _heroic:int
var _children_base_position: Dictionary = {}
var press_offset: Vector2 = Vector2(0.0, 4.0)

func setup(is_empty:bool, slot_index: int = 0, star: int = 0, total_star: int = 110, iron: int = 0, heroic:int = 0) -> void:
	_is_empty = is_empty
	_slot_index = slot_index
	_star = star
	_total_star = total_star
	_iron = iron
	_heroic = heroic

# Called when the node enters the scene tree for the first time.
func _ready() -> void:
	var children = get_children()
	for child in children:
		var child_control = child as Control
		if child_control == null:
			continue
		_children_base_position[child_control.get_instance_id()] = child_control.position
	
func _set_children_position_offset(is_add_offset:bool) -> void:
	var children = get_children()
	for child in children:
		var child_control = child as Control
		if child_control == null:
			continue
		var base_position = _children_base_position[child_control.get_instance_id()]
		if is_add_offset:
			base_position += press_offset
		child_control.position = base_position

func _on_button_down() -> void:
	_set_children_position_offset(true)
	
func _on_button_up() -> void:
	_set_children_position_offset(false)
