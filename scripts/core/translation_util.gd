class_name TranslationUtil

static func get_current_locale_name() -> String:
	var locale := TranslationServer.get_locale().replace("_", "-")
	if locale == "zh-Hans":
		return "zh-Hans"
	return "en"
