extends TextureButton

var _children_base_position: Dictionary = {}
var press_offset: Vector2 = Vector2(-4.0, 6.0)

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
