extends Window
class_name MessageBox

const MessageBoxScene := preload("res://scenes/control/message_box.tscn")

enum MessageBoxStyle
{
	YesNo,
	OkCancel
}

var _message_box_style: MessageBoxStyle = MessageBoxStyle.YesNo
var _text :String

signal closed(is_confirmed:bool)

static func create(message_style:MessageBoxStyle, text:String) -> MessageBox:
	var message_box:MessageBox = MessageBoxScene.instantiate()
	message_box.setup(message_style, text)
	return message_box
	
func setup(message_box_style:MessageBoxStyle, text:String) -> void:
	_text = text
	_message_box_style = message_box_style

func _ready() -> void:
	$CenterContainer/Text.text = _text
	if _message_box_style == MessageBoxStyle.YesNo:
		$HBoxContainer/FirstButton.text = tr("MESSAGEBOX_YES")
		$HBoxContainer/SecondButton.text = tr("MESSAGEBOX_NO")
	elif _message_box_style == MessageBoxStyle.OkCancel:
		$HBoxContainer/FirstButton.text = tr("MESSAGEBOX_OK")
		$HBoxContainer/SecondButton.text = tr("MESSAGEBOX_CANCEL")

func _on_yes_button_pressed() -> void:
	emit_signal("closed", true)
	queue_free()

func _on_no_button_pressed() -> void:
	emit_signal("closed", false)
	queue_free()
