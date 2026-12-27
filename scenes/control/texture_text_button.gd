class_name TextureTextButton
extends TextureButton

@export var text_texture_name: String:
	set(value):
		if text_texture_name == value:
			return
		text_texture_name = value
		if is_node_ready():
			_refresh_text_texture()
@onready var text_texture_rect: TextureRect = $"./TextTextureRect"
@onready var texture_btn: TextureButton = $"."
const ATLAS_DIR := "res://assets/atlas/"

# Called when the node enters the scene tree for the first time.
func _ready() -> void:
	_refresh_text_texture()

# Called every frame. 'delta' is the elapsed time since the previous frame.
func _process(_delta: float) -> void:
	pass

func _refresh_text_texture() -> void:
	if text_texture_name.is_empty():
		text_texture_rect.texture = null
		return
	var draw_mode = texture_btn.get_draw_mode()
	var draw_mode_name = ControlUtil.get_button_draw_mode_name(draw_mode)
	
	var locale_name:String = TranslationUtil.get_current_locale_name()
	var full_text_texture_name: String = "%s_%s_%s.png" % [text_texture_name, draw_mode_name, locale_name]
	text_texture_rect.texture = ResourceUtil.load_project_texture(full_text_texture_name)
	
func _on_button_down() -> void:
	_refresh_text_texture()

func _on_button_up() -> void:
	_refresh_text_texture()

func _on_mouse_entered() -> void:
	_refresh_text_texture()

func _on_mouse_exited() -> void:
	_refresh_text_texture()

func _on_pressed() -> void:
	pass # Replace with function body.
