extends Control

signal slot_selected(slot_index:int)

var _slot_index: int
var _total_star: int
var _slot_manager: SlotManager

func setup(slot_manager: SlotManager, slot_index:int, total_star: int = 110) -> void:
	_slot_index = slot_index
	_total_star = total_star
	_slot_manager = slot_manager
	_refresh_when_slot_changed()
	
# Called when the node enters the scene tree for the first time.
func _ready() -> void:
	_refresh_text_texture()

func _refresh_when_slot_changed() -> void:
	var slot = _slot_manager.get_slot(_slot_index)
	if slot == null:
		$EmptySlotButton.visible = true
		$ExistSlotButton.visible = false
		#$ExistSlotButton.mouse_filter = MOUSE_FILTER_IGNORE
		$EmptySlotButton.text_texture_name = "menu/main_menu_t_new_game"
	else:
		$EmptySlotButton.visible = false
		$ExistSlotButton.visible = true
		#$ExistSlotButton.mouse_filter = MOUSE_FILTER_STOP
		$ExistSlotButton/StarLabel.text = "%d/%d" % [slot.star, _total_star]
		$ExistSlotButton/IronLabel.text = str(slot.iron)
		$ExistSlotButton/HeroicLabel.text = str(slot.heroic)

func _on_press_offset_texture_button_pressed() -> void:
	pass # Replace with function body.

func _on_close_button_pressed() -> void:
	var confirm_dlg:MessageBox = MessageBox.create(MessageBox.MessageBoxStyle.YesNo, tr("MESSAGE_DELETE_SLOT_CONFIRM"))
	get_tree().root.add_child(confirm_dlg)
	confirm_dlg.closed.connect(_on_close_confirmed)

func _on_exist_slot_button_button_down() -> void:
	_refresh_text_texture()

func _on_exist_slot_button_button_up() -> void:
	_refresh_text_texture()
	
func _refresh_text_texture() -> void:
	var draw_mode = $ExistSlotButton.get_draw_mode()
	if draw_mode != BaseButton.DRAW_HOVER and draw_mode != BaseButton.DRAW_NORMAL:
		draw_mode = BaseButton.DRAW_NORMAL
	var draw_mode_name = ControlUtil.get_button_draw_mode_name(draw_mode)
	var locale_name = TranslationUtil.get_current_locale_name()
	var texture_name = "menu/main_menu_t_slot_%d_%s_%s.png" % [_slot_index + 1, draw_mode_name, locale_name]
	var text_texture = ResourceUtil.load_project_texture(texture_name)
	$ExistSlotButton/TextTextureRect.texture = text_texture

func _on_exist_slot_button_mouse_entered() -> void:
	_refresh_text_texture()

func _on_exist_slot_button_mouse_exited() -> void:
	_refresh_text_texture()

func _on_empty_slot_button_pressed() -> void:
	_slot_manager.add_default_slot(_slot_index)
	emit_signal("slot_selected", _slot_index)

func _on_close_confirmed(_is_confirmed:bool)	-> void:
	_slot_manager.clear_slot(_slot_index)
	_refresh_when_slot_changed()

func _on_exist_slot_button_pressed() -> void:
	emit_signal("slot_selected", _slot_index)
