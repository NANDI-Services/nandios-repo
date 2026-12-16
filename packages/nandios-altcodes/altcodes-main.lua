-- NandiOS: Windows-style Alt codes. Hold Alt, type the number on the numeric
-- keypad, release Alt: Alt+164 = ñ, Alt+0241 = ñ.
local fcitx = require("fcitx")

-- Codes 128-255 without a leading zero: IBM code page 437 (classic "ASCII" table)
local cp437 = "ÇüéâäàåçêëèïîìÄÅÉæÆôöòûùÿÖÜ¢£¥₧ƒáíóúñÑªº¿⌐¬½¼¡«»░▒▓│┤╡╢╖╕╣║╗╝╜╛┐└┴┬├─┼╞╟╚╔╩╦╠═╬╧╨╤╥╙╘╒╓╫╪┘┌█▄▌▐▀αßΓπΣσµτΦΘΩδ∞φε∩≡±≥≤⌠⌡÷≈°∙·√ⁿ²■ "
-- Codes 128-159 with a leading zero: Windows-1252
local cp1252 = { [128]="€", [130]="‚", [131]="ƒ", [132]="„", [133]="…", [134]="†", [135]="‡", [136]="ˆ",
  [137]="‰", [138]="Š", [139]="‹", [140]="Œ", [142]="Ž", [145]="‘", [146]="’", [147]="“", [148]="”",
  [149]="•", [150]="–", [151]="—", [152]="˜", [153]="™", [154]="š", [155]="›", [156]="œ", [158]="ž", [159]="Ÿ" }

-- keypad keysyms, with NumLock on and off
local digit = {}
for i = 0, 9 do digit[0xffb0 + i] = i end
for sym, n in pairs({ [0xff9e]=0, [0xff9c]=1, [0xff99]=2, [0xff9b]=3, [0xff96]=4, [0xff9d]=5,
                      [0xff98]=6, [0xff95]=7, [0xff97]=8, [0xff9a]=9 }) do digit[sym] = n end

local ALT_L, ALT = 0xffe9, 8
local typed = ""

local function char_for(s)
  local n = tonumber(s)
  if not n or n < 32 or n > 255 then return nil end
  if s:sub(1, 1) == "0" then
    if n >= 128 and n < 160 then return cp1252[n] end
    return utf8.char(n)
  end
  if n < 128 then return string.char(n) end
  local i = n - 127
  return cp437:sub(utf8.offset(cp437, i), utf8.offset(cp437, i + 1) - 1)
end

function nandios_alt_key(sym, state, release)
  if not release and (state & ALT) ~= 0 and digit[sym] then
    if #typed < 4 then typed = typed .. digit[sym] end
    return true
  end
  if release and digit[sym] and typed ~= "" then return true end
  if release and sym == ALT_L then
    local s = typed
    typed = ""
    if s ~= "" then
      local c = char_for(s)
      if c then fcitx.commitString(c) end
      -- the application must not see a lone Alt: it would open its menu bar
      return true
    end
  elseif not release and sym ~= ALT_L then
    typed = ""
  end
  return false
end

fcitx.watchEvent(fcitx.EventType.KeyEvent, "nandios_alt_key")
