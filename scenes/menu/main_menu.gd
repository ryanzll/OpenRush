extends Control

const NewGameMenuScene := preload("res://scenes/menu/new_game_menu.tscn")
const NewGameMenu := preload("res://scenes/menu/new_game_menu.gd")
var _current_sub_control: Control = null
var _current_sub_control_index : int = -1
# Called when the node enters the scene tree for the first time.
func _ready() -> void:
	pass

# Called every frame. 'delta' is the elapsed time since the previous frame.
func _process(_delta: float) -> void:
	pass

func _on_new_game_button_pressed() -> void:
	if _current_sub_control_index == 0:
		return
	_current_sub_control_index = 0
	if _current_sub_control:
		_current_sub_control.queue_free()
	_current_sub_control = NewGameMenuScene.instantiate() 
	var new_game_menu  = _current_sub_control as NewGameMenu
	new_game_menu.setup()
	_current_sub_control.position.x = 80
	_current_sub_control.position.y = 528
	$".".add_child(_current_sub_control)
	new_game_menu.slot_selected.connect(_on_slot_selected)
	
func _on_slot_selected(_slot_index:int) -> void:
	pass
