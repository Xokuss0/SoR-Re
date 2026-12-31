using System.Collections.Generic;
using UnityEngine;

/// <summary>
/// Localization of the offline-added UI (F1 options menu) and of the ambient line lookup.
/// The languages are the 8 values the game accepts in sessionDataBig.gameLanguage:
/// english, french, german, spanish, brazilian, russian, schinese, koreana.
/// Missing language or missing key falls back to English, then to the key itself.
/// Only reads the game language: nothing is stored, no .ssvsave field, no network.
/// </summary>
public static class OfflineLang
{
	public const string DefaultCode = "english";

	private static readonly string[] Codes = new string[]
	{
		"english",
		"french",
		"german",
		"spanish",
		"brazilian",
		"russian",
		"schinese",
		"koreana"
	};

	// key|english|french|german|spanish|brazilian|russian|schinese|koreana
	private const string TableData = @"hint|Options [F1]|Options [F1]|Optionen [F1]|Opciones [F1]|Opções [F1]|Настройки [F1]|选项 [F1]|옵션 [F1]
header|OPTIONS - Streets of Rogue|OPTIONS - Streets of Rogue|OPTIONEN - Streets of Rogue|OPCIONES - Streets of Rogue|OPÇÕES - Streets of Rogue|НАСТРОЙКИ - Streets of Rogue|选项 - Streets of Rogue|옵션 - Streets of Rogue
tab_display|Display|Affichage|Anzeige|Pantalla|Tela|Экран|显示|화면
tab_ai|AI|IA|KI|IA|IA|ИИ|人工智能|인공지능
tab_ambiance|Ambiance|Ambiance|Atmosphäre|Ambiente|Ambiente|Атмосфера|氛围|분위기
close|Close [F1]|Fermer [F1]|Schließen [F1]|Cerrar [F1]|Fechar [F1]|Закрыть [F1]|关闭 [F1]|닫기 [F1]
yes|Yes|Oui|Ja|Sí|Sim|Да|是|예
no|No|Non|Nein|No|Não|Нет|否|아니요
quality|Graphics quality|Qualité graphique|Grafikqualität|Calidad gráfica|Qualidade gráfica|Качество графики|画面质量|그래픽 품질
default|default|défaut|Standard|por defecto|padrão|по умолчанию|默认|기본값
quality_hint|Changes QualitySettings (shadows, AA, textures, lighting).|Change QualitySettings (ombres, AA, textures, lumière).|Ändert QualitySettings (Schatten, AA, Texturen, Licht).|Cambia QualitySettings (sombras, AA, texturas, luz).|Altera QualitySettings (sombras, AA, texturas, luz).|Меняет QualitySettings (тени, сглаживание, текстуры, свет).|更改 QualitySettings（阴影、抗锯齿、贴图、光照）。|QualitySettings 변경(그림자, 안티앨리어싱, 텍스처, 조명).
lighting|Lighting|Éclairage|Beleuchtung|Iluminación|Iluminação|Освещение|光照|조명
lighting_hint|Full = original, Med = no shadows (+15 % FPS), None = off (+94 % FPS); next level.|Full = d'origine, Med = sans ombres (+15 % FPS), None = coupé (+94 % FPS) ; au niveau suivant.|Full = Original, Med = ohne Schatten (+15 % FPS), None = aus (+94 % FPS); ab nächstes Level.|Full = original, Med = sin sombras (+15 % FPS), None = apagado (+94 % FPS); siguiente nivel.|Full = original, Med = sem sombras (+15 % FPS), None = desligado (+94 % FPS); próximo nível.|Full = оригинал, Med = без теней (+15 % FPS), None = выкл. (+94 % FPS); со следующего уровня.|Full = 原版，Med = 无阴影（+15 % FPS），None = 关闭（+94 % FPS）；下一关生效。|Full = 원본, Med = 그림자 없음(+15 % FPS), None = 끔(+94 % FPS); 다음 레벨 적용.
particles|Particle limit|Limite de particules|Partikelgrenze|Límite de partículas|Limite de partículas|Лимит частиц|粒子上限|파티클 제한
particles_hint|Caps ParticleSystem.maxParticles (100 % = default).|Plafonne ParticleSystem.maxParticles (100 % = défaut).|Begrenzt ParticleSystem.maxParticles (100 % = Standard).|Limita ParticleSystem.maxParticles (100 % = por defecto).|Limita ParticleSystem.maxParticles (100 % = padrão).|Ограничивает ParticleSystem.maxParticles (100 % = по умолчанию).|限制 ParticleSystem.maxParticles（100 % = 默认）。|ParticleSystem.maxParticles 제한(100 % = 기본값).
camera|Camera distance (zoom)|Distance caméra (zoom)|Kameraabstand (Zoom)|Distancia de cámara (zoom)|Distância da câmera (zoom)|Дистанция камеры (зум)|镜头距离（缩放）|카메라 거리(줌)
camera_hint|Multiplies orthographicSize (1.0x = default).|Multiplie orthographicSize (1.0x = défaut).|Multipliziert orthographicSize (1.0x = Standard).|Multiplica orthographicSize (1.0x = por defecto).|Multiplica orthographicSize (1.0x = padrão).|Умножает orthographicSize (1.0x = по умолчанию).|乘以 orthographicSize（1.0x = 默认）。|orthographicSize에 곱함(1.0x = 기본값).
aiticks|AI tick rate|Fréquence ticks IA|KI-Tickrate|Frecuencia de ticks de IA|Frequência de ticks da IA|Частота тиков ИИ|AI 更新频率|AI 틱 빈도
aiticks_hint|Spreads NPC AI over 1, 2 or 3 frames (100 % = default).|IA des PNJ étalée sur 1, 2 ou 3 images (100 % = défaut).|Verteilt NPC-KI auf 1, 2 oder 3 Bilder (100 % = Standard).|Reparte la IA de los PNJ en 1, 2 o 3 fotogramas (100 % = por defecto).|Distribui a IA dos NPCs em 1, 2 ou 3 quadros (100 % = padrão).|Распределяет ИИ NPC на 1, 2 или 3 кадра (100 % = по умолчанию).|将 NPC AI 分摊到 1、2 或 3 帧（100 % = 默认）。|NPC AI를 1, 2, 3프레임에 분산(100 % = 기본값).
maxfps|Max FPS|FPS max|Max. FPS|FPS máximos|FPS máx.|Макс. FPS|最高帧率|최대 FPS
maxfps_hint|Application.targetFrameRate (Unlimited = default).|Application.targetFrameRate (Illimité = défaut).|Application.targetFrameRate (Unbegrenzt = Standard).|Application.targetFrameRate (Ilimitado = por defecto).|Application.targetFrameRate (Ilimitado = padrão).|Application.targetFrameRate (Без ограничений = по умолчанию).|Application.targetFrameRate（不限制 = 默认）。|Application.targetFrameRate(무제한 = 기본값).
unlimited|Unlimited|Illimité|Unbegrenzt|Ilimitado|Ilimitado|Без ограничений|不限制|무제한
defaults_btn|Default values|Valeurs par défaut|Standardwerte|Valores por defecto|Valores padrão|По умолчанию|恢复默认值|기본값
mobile_btn|Mobile profile 60 FPS|Profil mobile 60 FPS|Mobilprofil 60 FPS|Perfil móvil 60 FPS|Perfil móvel 60 FPS|Мобильный профиль 60 FPS|移动配置 60 FPS|모바일 프로필 60 FPS
display_footer|Saved in prefs (not .ssvsave) - Mobile profile: Fastest, 50 % particles, AI 1 frame in 3, 60 FPS.|Sauvegarde : prefs (pas .ssvsave) - Profil mobile : Fastest, particules 50 %, IA 1 image sur 3, 60 FPS.|Gespeichert in Prefs (nicht .ssvsave) - Mobilprofil: Fastest, 50 % Partikel, KI 1 von 3 Bildern, 60 FPS.|Guardado en prefs (no .ssvsave) - Perfil móvil: Fastest, 50 % partículas, IA 1 de cada 3 fotogramas, 60 FPS.|Salvo em prefs (não .ssvsave) - Perfil móvel: Fastest, 50 % partículas, IA 1 a cada 3 quadros, 60 FPS.|Сохраняется в prefs (не .ssvsave) - Мобильный профиль: Fastest, 50 % частиц, ИИ 1 кадр из 3, 60 FPS.|保存在 prefs（不是 .ssvsave）- 移动配置：Fastest、粒子 50 %、AI 每 3 帧 1 次、60 FPS。|prefs에 저장(.ssvsave 아님) - 모바일 프로필: Fastest, 파티클 50 %, AI 3프레임 중 1, 60 FPS.
f1_title|1. Cautious curiosity|1. Curiosité prudente|1. Vorsichtige Neugier|1. Curiosidad prudente|1. Curiosidade prudente|1. Осторожное любопытство|1. 谨慎好奇|1. 조심스러운 호기심
f1_hint|Stops at a distance, looks at the noise, moves closer only if it sees it.|S'arrête à distance, regarde le bruit, avance seulement s'il voit.|Bleibt auf Abstand, schaut zum Geräusch, geht nur näher, wenn es etwas sieht.|Se detiene a distancia, mira el ruido y solo avanza si lo ve.|Para a uma distância, olha o barulho e só avança se enxergar.|Останавливается на расстоянии, смотрит на шум и подходит, только если видит.|在远处停下，查看声音来源，只有看见才靠近。|일정 거리에서 멈춰 소리를 살피고, 보일 때만 다가갑니다.
f2_title|4. Yield the way|4. Laisser passer|4. Platz machen|4. Dejar pasar|4. Dar passagem|4. Уступить дорогу|4. 让路|4. 비켜주기
f2_hint|Waits or steps aside when the player blocks a narrow passage.|Attend ou s'écarte quand le joueur bloque un passage étroit.|Wartet oder weicht aus, wenn der Spieler einen engen Durchgang blockiert.|Espera o se aparta cuando el jugador bloquea un paso estrecho.|Espera ou sai do caminho quando o jogador bloqueia uma passagem estreita.|Ждёт или отходит в сторону, когда игрок перекрывает узкий проход.|当玩家挡住狭窄通道时，等待或让到一边。|플레이어가 좁은 통로를 막으면 기다리거나 비켜갑니다.
f3_title|5. Small errands for civilians|5. Petites envies des civils|5. Kleine Wünsche der Zivilisten|5. Pequeños recados de civiles|5. Pequenas tarefas dos civis|5. Мелкие дела горожан|5. 平民的小差事|5. 시민들의 작은 심부름
f3_hint|Rare civilian errands (drink, ATM, toilet, supplies).|Courses rares des civils (boire, DAB, toilettes, provisions).|Seltene Besorgungen von Zivilisten (Trinken, Geldautomat, Toilette, Vorräte).|Recados poco frecuentes de civiles (beber, cajero, baño, provisiones).|Tarefas raras dos civis (beber, caixa eletrônico, banheiro, mantimentos).|Редкие дела горожан (питьё, банкомат, туалет, припасы).|平民偶尔办事（喝水、取款机、厕所、补给）。|시민의 가끔 심부름(음료, ATM, 화장실, 보급품).
f4_title|6. Gang alert on testimony|6. Alerte de gang sur témoignage|6. Bandenalarm nach Zeugenaussage|6. Alerta de banda por testimonio|6. Alerta de gangue por testemunho|6. Тревога банды по показаниям|6. 证人报警团伙|6. 증언에 따른 갱 경보
f4_hint|Only witnesses alert their nearby allies, not the whole gang.|Seuls les témoins alertent leurs alliés proches, pas tout le gang.|Nur Zeugen alarmieren ihre nahen Verbündeten, nicht die ganze Bande.|Solo los testigos alertan a sus aliados cercanos, no a toda la banda.|Só as testemunhas alertam seus aliados próximos, não a gangue toda.|Только свидетели поднимают тревогу среди близких союзников, а не вся банда.|只有证人会通知附近的同伙，而不是整个团伙。|증인만 가까운 동료에게 알리고 갱 전체에 알리지 않습니다.
f5_title|7. Greetings by social bond|7. Salutations selon le lien social|7. Begrüßung nach Beziehung|7. Saludos según el vínculo social|7. Cumprimentos conforme o vínculo social|7. Приветствия по отношениям|7. 按关系问候|7. 관계에 따른 인사
f5_hint|Greeting adapted to the bond (friendly, neutral, hostile).|Salutation adaptée au lien (amical, neutre, hostile).|Begrüßung passend zur Beziehung (freundlich, neutral, feindlich).|Saludo adaptado al vínculo (amistoso, neutral, hostil).|Cumprimento adaptado ao vínculo (amigável, neutro, hostil).|Приветствие по отношениям (дружеское, нейтральное, враждебное).|根据关系问候（友好、中立、敌对）。|관계에 맞춘 인사(우호적, 중립, 적대적).
f6_title|8. Chatter between neighbours|8. Bavardages entre voisins|8. Geplauder unter Nachbarn|8. Charla entre vecinos|8. Conversa entre vizinhos|8. Разговоры соседей|8. 邻里闲聊|8. 이웃과 잡담
f6_hint|Two idle civilians exchange a few words, no effect on the game.|Deux civils inactifs échangent quelques mots, sans effet sur le jeu.|Zwei untätige Zivilisten wechseln ein paar Worte, ohne Einfluss auf das Spiel.|Dos civiles inactivos intercambian unas palabras, sin efecto en el juego.|Dois civis inativos trocam algumas palavras, sem efeito no jogo.|Два бездельника-горожанина обмениваются парой слов, без влияния на игру.|两个闲着的平民聊几句话，对游戏没有影响。|한가한 시민 둘이 몇 마디 나누며 게임에는 영향이 없습니다.
f7_title|9. Contextual ambient lines|9. Répliques d'ambiance contextuelles|9. Kontextbezogene Atmosphären-Sprüche|9. Frases de ambiente contextuales|9. Falas de ambiente contextuais|9. Контекстные фразы атмосферы|9. 情境氛围台词|9. 상황별 분위기 대사
f7_hint|Contextual lines (job, place, event), texts in repliques.txt.|Répliques contextuelles (métier, lieu, événement), textes dans repliques.txt.|Kontextsprüche (Beruf, Ort, Ereignis), Texte in repliques.txt.|Frases contextuales (oficio, lugar, evento), textos en repliques.txt.|Falas contextuais (profissão, local, evento), textos em repliques.txt.|Контекстные фразы (профессия, место, событие), тексты в repliques.txt.|情境台词（职业、地点、事件），文本在 repliques.txt。|상황별 대사(직업, 장소, 사건), 텍스트는 repliques.txt.
classic_title|11. Classic AI (original behavior)|11. IA classique (comportement d'origine)|11. Klassische KI (Originalverhalten)|11. IA clásica (comportamiento original)|11. IA clássica (comportamento original)|11. Классический ИИ (исходное поведение)|11. 经典 AI（原版行为）|11. 클래식 AI(원래 동작)
classic_hint|Yes = all switches above set to No; No = individual settings.|Oui = tous les interrupteurs ci-dessus à Non ; Non = réglages individuels.|Ja = alle Schalter oben auf Nein; Nein = einzelne Einstellungen.|Sí = todos los interruptores de arriba a No; No = ajustes individuales.|Sim = todos os interruptores acima em Não; Não = ajustes individuais.|Да = все переключатели выше в Нет; Нет = отдельные настройки.|是 = 上方所有开关设为否；否 = 单独设置。|예 = 위의 모든 스위치를 아니요로; 아니요 = 개별 설정.
classic_btn|Classic AI (all No)|IA classique (tout à Non)|Klassische KI (alles Nein)|IA clásica (todo No)|IA clássica (tudo Não)|Классический ИИ (всё Нет)|经典 AI（全部关闭）|클래식 AI(모두 아니요)
prefs_note|prefs sor.ai.* (not .ssvsave)|prefs sor.ai.* (pas .ssvsave)|Prefs sor.ai.* (nicht .ssvsave)|prefs sor.ai.* (no .ssvsave)|prefs sor.ai.* (não .ssvsave)|prefs sor.ai.* (не .ssvsave)|prefs sor.ai.*（不是 .ssvsave）|prefs sor.ai.*(.ssvsave 아님)
amb_texts|Ambient texts: |Textes d'ambiance : |Atmosphärentexte: |Textos de ambiente: |Textos de ambiente: |Тексты атмосферы: |氛围文本：|분위기 텍스트: 
amb_loaded|Loaded: %d lines, %d categories.|Texte chargé : %d répliques, %d catégories.|Geladen: %d Zeilen, %d Kategorien.|Cargado: %d frases, %d categorías.|Carregado: %d falas, %d categorias.|Загружено: %d строк, %d категорий.|已加载：%d 句，%d 个类别。|불러온 줄 %d개, 카테고리 %d개.
amb_missing|File missing or empty: no text (the game continues normally).|Fichier absent ou vide : aucun texte (le jeu continue normalement).|Datei fehlt oder ist leer: kein Text (das Spiel läuft normal weiter).|Archivo ausente o vacío: sin texto (el juego sigue normal).|Arquivo ausente ou vazio: sem texto (o jogo continua normal).|Файл отсутствует или пуст: текста нет (игра продолжается как обычно).|文件缺失或为空：没有文本（游戏照常继续）。|파일이 없거나 비어 있음: 텍스트 없음(게임은 정상 진행).
amb_categories|Categories: |Catégories : |Kategorien: |Categorías: |Categorias: |Категории: |类别：|카테고리: 
amb_reload_btn|Reload texts|Recharger les textes|Texte neu laden|Recargar textos|Recarregar textos|Перезагрузить тексты|重新加载文本|텍스트 다시 불러오기
amb_reload_hint|External file, editable without rebuilding.|Fichier externe, modifiable sans rebuild.|Externe Datei, ohne Neubau änderbar.|Archivo externo, editable sin recompilar.|Arquivo externo, editável sem recompilar.|Внешний файл, правится без пересборки.|外部文件，无需重新构建即可修改。|외부 파일, 재빌드 없이 수정 가능.
back|Back|Retour|Zurück|Volver|Voltar|Назад|返回|뒤로
settings_tab|Offline options|Options hors ligne|Offline-Optionen|Opciones offline|Opções offline|Настройки офлайн|离线选项|오프라인 옵션
amb_note|Switches 7, 8 and 9 are the same as on the AI page.|Les interrupteurs 7, 8 et 9 sont les mêmes que sur la page IA.|Die Schalter 7, 8 und 9 sind dieselben wie auf der KI-Seite.|Los interruptores 7, 8 y 9 son los mismos que en la página de IA.|Os interruptores 7, 8 e 9 são os mesmos da página de IA.|Переключатели 7, 8 и 9 те же, что на вкладке ИИ.|开关 7、8 和 9 与 AI 页面相同。|스위치 7, 8, 9는 AI 페이지와 같습니다.
touch_attack|Attack|Attaque|Angriff|Atacar|Atacar|Атака|攻击|공격
touch_interact|Interact|Interagir|Interagieren|Interactuar|Interagir|Взаимодействие|互动|상호작용
touch_items|Items|Objets|Gegenstände|Objetos|Itens|Предметы|物品|아이템";

	private static Dictionary<string, string[]> table;
	private static Font cachedCjkFont;
	private static bool cjkFontTried;

	public static string Code()
	{
		string lang = null;
		try
		{
			GameController gc = GameController.gameController;
			if (gc != null && gc.sessionDataBig != null)
			{
				lang = gc.sessionDataBig.gameLanguage;
			}
		}
		catch
		{
			lang = null;
		}
		return Normalize(lang);
	}

	public static string Normalize(string lang)
	{
		if (string.IsNullOrEmpty(lang))
		{
			return DefaultCode;
		}
		string lower = lang.Trim().ToLowerInvariant();
		for (int i = 0; i < Codes.Length; i++)
		{
			if (Codes[i] == lower)
			{
				return lower;
			}
		}
		return DefaultCode;
	}

	private static int IndexOf(string code)
	{
		for (int i = 0; i < Codes.Length; i++)
		{
			if (Codes[i] == code)
			{
				return i;
			}
		}
		return 0;
	}

	private static void EnsureTable()
	{
		if (table != null)
		{
			return;
		}
		Dictionary<string, string[]> temp = new Dictionary<string, string[]>();
		string[] lines = TableData.Split('\n');
		for (int i = 0; i < lines.Length; i++)
		{
			string line = lines[i].Trim();
			if (line.Length == 0)
			{
				continue;
			}
			string[] parts = line.Split('|');
			if (parts.Length < 1 + Codes.Length)
			{
				continue;
			}
			string[] row = new string[Codes.Length];
			for (int c = 0; c < Codes.Length; c++)
			{
				row[c] = parts[c + 1];
			}
			temp[parts[0]] = row;
		}
		table = temp;
	}

	/// <summary>UI string for the current game language (English fallback, then the key).</summary>
	public static string T(string key)
	{
		return T(key, Code());
	}

	public static string T(string key, string lang)
	{
		EnsureTable();
		string[] row;
		if (!table.TryGetValue(key, out row))
		{
			return key;
		}
		string value = row[IndexOf(Normalize(lang))];
		if (string.IsNullOrEmpty(value))
		{
			value = row[0];
		}
		return string.IsNullOrEmpty(value) ? key : value;
	}

	/// <summary>Replaces one "%d" placeholder with a number (no culture dependency).</summary>
	public static string Arg(string text, int value)
	{
		return text.Replace("%d", value.ToString(System.Globalization.CultureInfo.InvariantCulture));
	}

	/// <summary>
	/// IMGUI font for the current language: Russian font for Cyrillic, Munro expanded for the
	/// accented Latin languages, a dynamic OS font for Chinese/Korean, Munro pixel font otherwise.
	/// </summary>
	public static Font MenuFont(GameController gc, Font baseFont)
	{
		if (gc == null)
		{
			return baseFont;
		}
		string code = Code();
		if (code == "russian" && gc.russianFont != null)
		{
			return gc.russianFont;
		}
		if (code == "french" || code == "german" || code == "spanish" || code == "brazilian")
		{
			if (gc.munroExpandedFont != null)
			{
				return gc.munroExpandedFont;
			}
		}
		if (code == "schinese" || code == "koreana")
		{
			if (!cjkFontTried)
			{
				cjkFontTried = true;
				try
				{
					cachedCjkFont = Font.CreateDynamicFontFromOSFont(new string[]
					{
						"Noto Sans CJK SC",
						"Noto Sans CJK KR",
						"Microsoft YaHei",
						"Malgun Gothic",
						"WenQuanYi Zen Hei",
						"PingFang SC",
						"Apple SD Gothic Neo",
						"Arial Unicode MS",
						"sans-serif"
					}, 14);
				}
				catch
				{
					cachedCjkFont = null;
				}
			}
			if (cachedCjkFont != null)
			{
				return cachedCjkFont;
			}
		}
		return baseFont;
	}
}
