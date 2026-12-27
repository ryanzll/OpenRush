class_name ControlUtil

static func get_button_draw_mode_name(draw_mode:BaseButton.DrawMode) -> String:
	var draw_mode_name: String
	if draw_mode == BaseButton.DRAW_HOVER:
		draw_mode_name = "hover"
	elif draw_mode == BaseButton.DRAW_PRESSED:
		draw_mode_name = "down"
	else:
		draw_mode_name = "normal"
	return draw_mode_name
