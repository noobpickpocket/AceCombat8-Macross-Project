--[[ ===========================================================================

	プレイヤーのイベントをまとめたスクリプトファイル。(S.Egami)

=========================================================================== --]]

--[[ =================================================================
	プレイヤー演出総合のトリガー＆イベント
================================================================= --]]

function PLAYER_EVENT_COMMON()
	-- ダメージイベント
	PLAYER_HP_COMMON({UNIT="PLAYER1"})
	PARTNER_HP_COMMON({UNIT="PLAYER2"})
	PARTNER_HP_COMMON({UNIT="PLAYER3"})

	-- スキル、SPAイベント
	PLAYER_USP_COMMON({UNIT="PLAYER1"})
	PLAYER_USP_COMMON({UNIT="PLAYER2"})
	PLAYER_USP_COMMON({UNIT="PLAYER3"})

	-- パージ、弾切れイベント
	PLAYER_EMPTY_COMMON({UNIT="PLAYER1"})

	-- 僚機指示
	PLAYER_COMMOND_COMMON({UNIT="PLAYER1"})
--	print( "printオペレータ：", pilot_info[オペレータ].VID )
--	print( "printプレイヤー１：", pilot_info[obj_info["PLAYER1"].PID].VID, pilot_info[obj_info["PLAYER1"].SID].VID )
--	print( "printプレイヤー２：", pilot_info[obj_info["PLAYER2"].PID].VID, pilot_info[obj_info["PLAYER2"].SID].VID )
--	print( "printプレイヤー３：", pilot_info[obj_info["PLAYER3"].PID].VID, pilot_info[obj_info["PLAYER3"].SID].VID )

	if( pilot_info[オペレータ].VID == pilot_info[obj_info["PLAYER1"].PID].VID )then
		オペレータ = obj_info["PLAYER1"].PID
		sys_info[SYS_INFO_OP_ID] = obj_info["PLAYER1"].PID
	elseif( pilot_info[オペレータ].VID == pilot_info[obj_info["PLAYER2"].PID].VID )then
		オペレータ = obj_info["PLAYER2"].PID
		sys_info[SYS_INFO_OP_ID] = obj_info["PLAYER2"].PID
	elseif( pilot_info[オペレータ].VID == pilot_info[obj_info["PLAYER3"].PID].VID )then
		オペレータ = obj_info["PLAYER3"].PID
		sys_info[SYS_INFO_OP_ID] = obj_info["PLAYER3"].PID
	elseif( pilot_info[オペレータ].VID == pilot_info[obj_info["PLAYER1"].SID].VID )then
		オペレータ = obj_info["PLAYER1"].SID
		sys_info[SYS_INFO_OP_ID] = obj_info["PLAYER1"].SID
	elseif( pilot_info[オペレータ].VID == pilot_info[obj_info["PLAYER2"].SID].VID )then
		オペレータ = obj_info["PLAYER2"].SID
		sys_info[SYS_INFO_OP_ID] = obj_info["PLAYER2"].SID
	elseif( pilot_info[オペレータ].VID == pilot_info[obj_info["PLAYER3"].SID].VID )then
		オペレータ = obj_info["PLAYER3"].SID
		sys_info[SYS_INFO_OP_ID] = obj_info["PLAYER3"].SID
	end
--	print( "printオペレータ：", オペレータ )
end

--[[ =================================================================
	ゲームオーバーイベント
================================================================= --]]
function PLAYER_FAILED()

	BEFORE_FAIL_EVENT()
	AFTER_FAIL_EVENT()

end

--[[ =================================================================
	プレイヤーダメージのトリガー＆イベント
================================================================= --]]

-- 自機用
function PLAYER_HP_COMMON(ex_table)
	ex_table.undo = true
	AddEventTrigger("PLAYER_AFK",	99,	CMP, (var.sys_info[SYS_INFO_AFK_CNT]/30) >= 1.5*60, ex_table)	-- 離席イベント
	AddEventTrigger("PLAYER_AFK2",	99,	CMP, (var.sys_info[SYS_INFO_AFK_CNT]/30) >= 2*60, ex_table)	-- 離席イベント２
	if( obj_info[ex_table.UNIT].HPP > 91 )then	-- 精度の悪さを１加算でカバー
		AddEventTrigger("PLAYER_HP90",	89,	DURAB, TR_ANYBODY, ex_table.UNIT, 90, ex_table)
	end
	if( obj_info[ex_table.UNIT].HPP > 76 )then
		AddEventTrigger("PLAYER_HP75",	88,	DURAB, TR_ANYBODY, ex_table.UNIT, 75, ex_table)
	end
	if( obj_info[ex_table.UNIT].HPP > 51 )then
		AddEventTrigger("PLAYER_HP50",	87,	DURAB, TR_ANYBODY, ex_table.UNIT, 50, ex_table)
	end
	if( obj_info[ex_table.UNIT].HPP > 31 )then
		AddEventTrigger("PLAYER_HP30",	86,	DURAB, TR_ANYBODY, ex_table.UNIT, 30, ex_table)
	end
	AddEventTrigger("PLAYER_HP00",	 1,	DURAB, TR_ANYBODY, ex_table.UNIT, 00, ex_table)
end

-- 僚機用
function PARTNER_HP_COMMON(ex_table)
	ex_table.undo = true
	if( obj_info[ex_table.UNIT].HPP > 91 )then
		AddEventTrigger("PLAYER_HP90",	89,	DURAB, TR_ANYBODY, ex_table.UNIT, 90, ex_table)
	end
	if( obj_info[ex_table.UNIT].HPP > 76 )then
		AddEventTrigger("PLAYER_HP75",	88,	DURAB, TR_ANYBODY, ex_table.UNIT, 75, ex_table)
	end
	if( obj_info[ex_table.UNIT].HPP > 51 )then
		AddEventTrigger("PLAYER_HP50",	87,	DURAB, TR_ANYBODY, ex_table.UNIT, 50, ex_table)
	end
	if( obj_info[ex_table.UNIT].HPP > 31 )then
		AddEventTrigger("PLAYER_HP30",	86,	DURAB, TR_ANYBODY, ex_table.UNIT, 30, ex_table)
	end
	AddEventTrigger("PARTNER_REV",	98,	OBJFLAG, ex_table.UNIT, OBJFLAG_RESTORE, ex_table)	-- 復活
	if( obj_info[ex_table.UNIT].HPP ~= 0 )then
		AddEventTrigger("PARTNER_HELP",	99,	PASSSEC, var[ex_table.UNIT .. "_HP00_END"], 30, ex_table)	-- 救援要請
		ex_table.eventend = var[ex_table.UNIT .. "_HP00_END"]
		AddEventTrigger("PARTNER_HP00",	85,	DURAB, TR_ANYBODY, ex_table.UNIT, 00, ex_table)
	end
end

-- 離席イベント
function PLAYER_AFK(arg)
	SITU_VOICE_EVENT( { SITU=SITU_AFK, MY_TALK=false } )
end

function PLAYER_AFK2(arg)
	local sid = obj_info["PLAYER1"].SID
	if( GetEQPri() > EQ_PRI_SITU and sid ~= -1 and 
		( sys_info[SYS_INFO_BASE_NAME] == "mm_island" or sys_info[SYS_INFO_BASE_NAME] == "mm_desert" or sys_info[SYS_INFO_BASE_NAME] == "mm_iceland" ) )then
		ClearEQ()
		SetEQPri( EQ_PRI_SITU )
		
		if( sys_info[SYS_INFO_BASE_NAME] == "mm_island" )then
			BattleSpeak( sid, { 2790, 2800 } )	-- 浮島感想
		elseif( sys_info[SYS_INFO_BASE_NAME] == "mm_desert" )then
			BattleSpeak( sid, { 2810, 2820 } )	-- 砂漠感想
		elseif( sys_info[SYS_INFO_BASE_NAME] == "mm_iceland" )then
			BattleSpeak( sid, { 2830, 2840 } )	-- 氷河感想
		end
		DeleteSpeak()
	end
end

function PLAYER_HP90(arg)
	-- 耐久力が一気に減った場合の対処
	if (obj_info[arg.this].HPP <= 75) then
		return
	end

	if(IsEQBusy() == false)then
		BattleSpeakNW(arg.this, {1240, 1250, 1260})	-- パイロットHP80
		EQShake(arg.this, SHAKE_HP80_WIDTH, SHAKE_HP80_SEC)
		WaitSpeak(arg.this)
		DeleteSpeak()
	end

end

function PLAYER_HP75(arg)
	-- 耐久力が一気に減った場合の対処
	if (obj_info[arg.this].HPP <= 50) then
		return
	end
	
	if(IsEQBusy() == false)then
		if (IsExistFriend(arg.this)) then	-- 顔絵とドッペルチェック
			BattleSpeakNW(arg.this, {1270, 1280, 1290})	-- パイロットHP60
			EQShake(arg.this, SHAKE_HP60_WIDTH, SHAKE_HP60_SEC)
			WaitSpeak(arg.this)
			DeleteSpeak()
		end
	end
end

function PLAYER_HP50(arg)
	-- 耐久力が一気に減った場合の対処
	if (obj_info[arg.this].HPP <= 30) then
		return
	end
	
	if(IsEQBusy() == false)then
		if( GetEQPri() > EQ_PRI_HP50 )then
			SetEQPri( EQ_PRI_HP50 )

			if (IsExistFriend(arg.this)) then	-- 顔絵とドッペルチェック
				BattleSpeakNW(arg.this, {1300, 1310, 1320})	-- パイロットHP40
				EQShake(arg.this, SHAKE_HP40_WIDTH, SHAKE_HP40_SEC)
				WaitSpeak(arg.this)
			end
			
			-- サポートの心配台詞
			local vid =  {1390, 1400, 1410}	-- 友軍HP50
			local unit = obj_info[arg.this].SID
			if( unit == -1 or ( IsSuperior( unit, arg.this ) and IsPilot( unit ) == false ) )then	-- サポートがいない、もしくはサポートが上官用台詞をもっていない
				if( arg.this == "PLAYER1" )then
					unit = GetAlivePartner()
				else
					unit = "PLAYER1"
				end
			end
			
			if( unit and TalkUniqueFriendHP50Voice( unit, arg.this ) == false )then	-- 特殊友軍HP50台詞
				if( IsSuperior( unit, arg.this ) )then
					vid = {2210}	-- 友軍HP50上官用
				end
				if( vid )then
					BattleSpeak( unit, vid )
				end
			end
			DeleteSpeak()
		end
	end

end

function PLAYER_HP30(arg)
	-- 耐久力が一気に減った場合の対処
	if(obj_info[arg.this].HP <= 0)then
		return
	end
	
	if(IsEQBusy() == false)then
		BattleSpeakNW(arg.this, {1330, 1340, 1350})	-- パイロットHP20
		EQShake(arg.this, SHAKE_HP20_WIDTH, SHAKE_HP20_SEC)
		WaitSpeak(arg.this)
		DeleteSpeak()
	end

end

function PLAYER_HP00(arg)

	BEFORE_FAIL_EVENT()

	ClearEQ()
	SetEQPri( EQ_PRI_HP00 )
		
	BattleSpeakNW(arg.this, {1360, 1370, 1380})	-- パイロットHP00汎用
	EQShake(arg.this, SHAKE_HP00_WIDTH, SHAKE_HP00_SEC)
	WaitSpeak(arg.this)

	if( オペレータ ~= -1 and GetPPID(オペレータ) ~= GetPPID(arg.this) )then
		if( TalkUniqueFriendHP00Voice( オペレータ, GetPPID(arg.this) ) == false )then	-- 特殊友軍HP00台詞
			BattleSpeak(オペレータ, 100180)	-- 自機が撃墜される
		end
	end

	-- サポートの心配台詞
	local vid = {1420, 1430, 1440}	-- 友軍HP00
	local unit = obj_info[arg.this].SID
	if( unit == -1 or ( IsSuperior( unit, arg.this ) and IsPilot( unit ) == false ) )then	-- サポートがいない、もしくはサポートが上官用台詞をもっていない
		if( arg.this == "PLAYER1" )then
			unit = GetAlivePartner()
		else
			unit = "PLAYER1"
		end
	end
	if( unit and IsOperator(unit) == false and TalkUniqueFriendHP00Voice( unit, arg.this ) == false )then	-- 特殊友軍HP00台詞
		if( IsSuperior( unit, arg.this ) )then
			vid = {2220}	-- 友軍HP00上官用
		end
		if( vid )then
			BattleSpeak( unit, vid )
		end
	end
	DeleteSpeak()
	
	AFTER_FAIL_EVENT()

end

function PARTNER_HP00(arg)

	-- 僚機撃墜のARK表示
	CreateArk(警告僚機撃墜)
	
	if( GetEQPri() >= EQ_PRI_HP00 )then
		SetEQPri( EQ_PRI_HP00 )
		BattleSpeakNW(arg.this, {1360, 1370, 1380})	-- パイロットHP00汎用
		EQShake(arg.this, SHAKE_HP00_WIDTH, SHAKE_HP00_SEC)
		WaitSpeak(arg.this)

		if( オペレータ ~= -1 and GetPPID(オペレータ) ~= GetPPID(arg.this) )then
			if( TalkUniqueFriendHP00Voice( オペレータ, GetPPID(arg.this) ) == false )then	-- 特殊友軍HP00台詞
				BattleSpeak(オペレータ, 100230)	-- 僚機が撃墜される
			end
		end

		-- サポートの心配台詞
		local vid = {1420, 1430, 1440}	-- 友軍HP00
		local unit = obj_info[arg.this].SID
		if( unit == -1 or ( IsSuperior( unit, arg.this ) and IsPilot( unit ) == false ) )then	-- サポートがいない、もしくはサポートが上官用台詞をもっていない
			if( arg.this == "PLAYER1" )then
				unit = GetAlivePartner()
			else
				unit = "PLAYER1"
			end
		end
		if( IsOperator(unit) == false and TalkUniqueFriendHP00Voice( unit, arg.this ) == false )then	-- 特殊友軍HP00台詞
			if( IsSuperior( unit, arg.this ) )then
				vid = {2220}	-- 友軍HP00上官用
			end
			if( unit and vid )then
				BattleSpeak( unit, vid )
			end
		end
		DeleteSpeak()
	end

	WaitTime(TELOP_WAIT)
	DeleteArk()
	WaitArk()
end

-- 救援要請
function PARTNER_HELP(arg)
	
	local unit = arg.ex_table.UNIT

	if( obj_info[unit].HP ~= 0 )then
		return
	end

	if( GetEQPri() > EQ_PRI_SITU )then
		ClearEQ()
		SetEQPri( EQ_PRI_SITU )
		
		if( IsSuperior( unit, "PLAYER1" ) )then
			BattleSpeak( unit, 2540 )	-- 救援待ち（上官）
		else
			BattleSpeak( unit, { 2520, 2530 } )	-- 救助待ち
		end
		if( IsSuperior( "PLAYER1", unit ) )then
			BattleSpeak( "PLAYER1", 2760 )	-- 救援台詞（上官）
		else
			BattleSpeak( "PLAYER1", 2750 )	-- 救援台詞
		end
		DeleteSpeak()
	end
end

-- 復活
function PARTNER_REV(arg)

	local unit = arg.ex_table.UNIT
	SITU_VOICE_EVENT( { SITU=SITU_THANKS, UNIT=unit } )

end

--[[ =================================================================
	パージ、弾切れのトリガー＆イベント
================================================================= --]]
function PLAYER_EMPTY_COMMON(arg)
	arg.undo = true
	AddEventTrigger("PLAYER_PKBREAK",	99,	OBJFLAG, arg.UNIT, OBJFLAG_PKBREAK, arg)
	AddEventTrigger("PLAYER_PKPURGE",	99,	OBJFLAG, arg.UNIT, OBJFLAG_PKPURGE, arg)
--	AddEventTrigger("PLAYER_EMPTY",		99,	OBJFLAG, arg.UNIT, OBJFLAG_MWEMPTY, arg)
	AddEventTrigger("PLAYER_EMPTY",		99,	OBJFLAG, arg.UNIT, OBJFLAG_EWEMPTY, arg)
end

function PLAYER_PKBREAK(arg)

	if(IsEQBusy() == false)then
		BattleSpeak(arg.this, {2470, 2480, 2490})	-- 追加装備破壊
		DeleteSpeak()
	end

end

function PLAYER_PKPURGE(arg)

	if(IsEQBusy() == false)then
		BattleSpeak(arg.this, {2500, 2510})	-- 追加装備パージ
		DeleteSpeak()
	end

end

function PLAYER_EMPTY(arg)

	if(IsEQBusy() == false)then
		EQVoice(arg.this, {2440, 2450})	-- 弾切れ
--		BattleSpeak(arg.this, {2440, 2450, 2460})	-- 弾切れ
--		DeleteSpeak()
	end

end

--[[ =================================================================
	僚機指示のトリガー＆イベント
================================================================= --]]
function PLAYER_COMMOND_COMMON(arg)
	arg.undo = true
	AddEventTrigger( "PLAYER_COMMOND", 	98,	CMP,	僚機指示 ~= 0, arg )
end

function PLAYER_COMMOND(arg)

	local unit
	if( GetCockpitCommandTargetNum() == 1 )then
		unit = "PLAYER2"
	else
		unit = "PLAYER3"
	end

	local type = GetCockpitCommandType() --- １：追従、２：集合、３：SP、４：スキル

	if( GetEQPri() > EQ_PRI_COMMAND )then
		ClearEQ()
		SetEQPri( EQ_PRI_COMMAND )

print( "commandtype=", type )
print( "commandtarget=", unit )

		if( type == 指示追従 )then
			if( IsSuperior( "PLAYER1", unit ) )then
				BattleSpeak( "PLAYER1", 2310 )	-- 指示変更ノーマル（上官）
			else
				BattleSpeak( "PLAYER1", { 2290, 2300 } )	-- 指示変更ノーマル
			end
			if( IsSuperior( unit, "PLAYER1" ) )then
				BattleSpeak( unit, 2430 )	-- 指示変更返答（上官）
			else
				BattleSpeak( unit, { 2410, 2420 } )	-- 指示変更返答
			end
			DeleteSpeak()
		elseif( type == 指示集合 )then
			if( IsSuperior( "PLAYER1", unit ) )then
				BattleSpeak( "PLAYER1", 2340 )	-- 指示変更集合（上官）
			else
				BattleSpeak( "PLAYER1", { 2320, 2330 } )	-- 指示変更集合
			end
			if( IsSuperior( unit, "PLAYER1" ) )then
				BattleSpeak( unit, 2430 )	-- 指示変更返答（上官）
			else
				BattleSpeak( unit, { 2410, 2420 } )	-- 指示変更返答
			end
			DeleteSpeak()
		elseif( type == 指示SP )then
--[[
			if( IsSuperior( "PLAYER1", unit ) )then
				BattleSpeak( "PLAYER1", 2400 )	-- 指示変更ＳＰ（上官）
			else
				BattleSpeak( "PLAYER1", { 2380, 2390 } )	-- 指示変更ＳＰ
			end
--]]
		elseif( type == 指示スキル )then
--[[
			if( IsSuperior( "PLAYER1", unit ) )then
				BattleSpeak( "PLAYER1", 2370 )	-- 指示変更スキル（上官）
			else
				BattleSpeak( "PLAYER1", { 2350, 2360 } )	-- 指示変更スキル
			end
--]]
		end
	end
	ResetCockpitCommand() --- 僚機指示情報をリセット.

end

--[[ =================================================================
	SP使用時のトリガー＆イベント
================================================================= --]]
function PLAYER_USP_COMMON( arg )
	arg.undo = true
	AddEventTrigger( "PLAYER_USP",		99,	OBJFLAG,	arg.UNIT,	OBJFLAG_USESP,	arg )
	AddEventTrigger( "PLAYER_UWSP",		99,	OBJFLAG,	arg.UNIT,	OBJFLAG_USEWSP,	arg )
	AddEventTrigger( "PLAYER_UCSKL",	99,	OBJFLAG,	arg.UNIT,	OBJFLAG_CSKILLINVOKE,	arg )
	AddEventTrigger( "PLAYER_UASKL",	99,	OBJFLAG,	arg.UNIT,	OBJFLAG_ASKILLINVOKE,	arg )
end

-- SPA発動
SKILL_SPA_LIST = {
	{	ID=MB_01Q,	ARK="skill_mln"	},	-- VF-1J  ミレーヌ機
	{	ID=MB_112,	ARK="skill_min"	},	-- VF-11C ミーナ機
	{	ID=MB_194,	ARK="skill_nkb"	},	-- VF-19改
	{	ID=MB_29F,	ARK="skill_shr"	},	-- YF-29（30th）
}
-- SPA発動
function PLAYER_USP(arg)
	local spa_list = SKILL_SPA_LIST
	
	if( GetEQPri() > EQ_PRI_COMMAND )then
		ClearEQ()
		SetEQPri( EQ_PRI_COMMAND )
		
		if( CMN_MINDCONTROL )then
--			BattleSpeak( arg.this, {2160} )	-- 洗脳敵にSPA
			EQVoice( arg.this, {2160} )	-- 洗脳敵にSPA
		else
--			BattleSpeak( arg.this, {1060, 1070, 1080} )	-- SP使用
			EQVoice( arg.this, {1060, 1070, 1080} )	-- SP使用
		end
		
		DeleteSpeak()
		for idx = 1, #spa_list do
			if( obj_info[arg.this].ID == spa_list[idx].ID )then
				EQCreateArk( spa_list[idx].ARK )
				EQWaitArk()
				EQDeleteArk()
				EQWaitArk()
			end
		end
	end
end


-- 合体SPA発動
function PLAYER_UWSP(arg)
	local spa_list = SKILL_SPA_LIST
	
	if( GetEQPri() > EQ_PRI_COMMAND )then
		ClearEQ()
		SetEQPri( EQ_PRI_COMMAND )
		
		if( CMN_MINDCONTROL )then
--			BattleSpeak( arg.this, {2160} )	-- 洗脳敵にSPA
			EQVoice( arg.this, {2160} )	-- 洗脳敵にSPA
			if( IsExistPartner( "PLAYER2" )  )then
				EQVoice( "PLAYER2", {2160} )	-- 洗脳敵にSPA
			elseif( IsExistPartner( "PLAYER3" ) )then
				EQVoice( "PLAYER3", {2160} )	-- 洗脳敵にSPA
			end
		else
--			BattleSpeak( arg.this, {1060, 1070, 1080} )	-- SP使用
			EQVoice( arg.this, {1060, 1070, 1080} )	-- SP使用
			if( IsExistPartner( "PLAYER2" )  )then
				EQVoice( "PLAYER2", {1060, 1070, 1080} )	-- SP使用
			elseif( IsExistPartner( "PLAYER3" ) )then
				EQVoice( "PLAYER3", {1060, 1070, 1080} )	-- SP使用
			end
		end
		
		DeleteSpeak()
		for idx = 1, #spa_list do
			if( obj_info[arg.this].ID == spa_list[idx].ID )then
				EQCreateArk( spa_list[idx].ARK )
				EQWaitArk()
				EQDeleteArk()
				EQWaitArk()
			end
		end
	end
end


-- スキル発動
SKILL_ARK_LIST = {
	{	SID=PO_MIN,	ARK="skill_min",	VID={1740,1920,2030,2040}	},	-- ミーナ
	{	SID=PO_MI1,	ARK="skill_min",	VID={1740,1920,2030,2040}	},	-- ミーナ
	{	SID=PO_MI2,	ARK="skill_mi1",	VID={1740,1920,2030,2040}	},	-- ミーナ
	{	SID=PO_MI3,	ARK="skill_min",	VID={1740,1920,2030,2040}	},	-- ミーナ
	{	SID=PA_SAR,	ARK="skill_sar",	VID={1730,1910,2040,2070}	},	-- サラ
	{	SID=PA_MAO,	ARK="skill_mao",	VID={1020,1730,1740,2030}	},	-- マオ
	{	SID=PS_LY1,	ARK="skill_lyn",	VID={1720,1740,1910,1920}	},	-- ミンメイ
	{	SID=PS_LY2,	ARK="skill_lyn",	VID={1720,1740,1910,1920}	},	-- ミンメイ
	{	SID=PS_LYN,	ARK="skill_lyn",	VID={1720,1740,1910,1920}	},	-- ミンメイ
	{	SID=PS_MIS,	ARK="skill_mis",	VID={1720,2030,2040,2680}	},	-- 未沙
	{	SID=PP_MYU,	ARK="skill_myu",	VID={1730,1740,1910,2060}	},	-- ミュン
	{	SID=PX_SRA,	ARK="skill_sra",	VID={1020,1730,1740,1910}	},	-- シャロン
	{	SID=P7_MLN,	ARK="skill_mln",	VID={1010,1020,1730,1740}	},	-- ミレーヌ
	{	SID=P7_NKB,	ARK="skill_nkb",	VID={0000,1010,1730,1740}	},	-- バサラ
	{	SID=P7_NK1,	ARK="skill_nkb",	VID={0000,1010,1730,1740}	},	-- バサラ
	{	SID=PF_RN1,	ARK="skill_rn1",	VID={1730,1910,2040,2050}	},	-- ランカ
	{	SID=PF_RN2,	ARK="skill_rn2",	VID={1730,1910,2040,2050}	},	-- ランカ
	{	SID=PF_RN3,	ARK="skill_rn3",	VID={1730,1910,1930,2040}	},	-- ランカ
	{	SID=PF_RNK,	ARK="skill_rnk",	VID={1730,1910,1930,2040}	},	-- ランカ
	{	SID=PF_SH1,	ARK="skill_sh1",	VID={1720,1740,1910,1920}	},	-- シェリル
	{	SID=PF_SH2,	ARK="skill_sh2",	VID={1720,1740,1910,1920}	},	-- シェリル
	{	SID=PF_SH3,	ARK="skill_sh3",	VID={1720,1740,1910,1930}	},	-- シェリル
	{	SID=PF_SHE,	ARK="skill_she",	VID={1720,1740,1910,1930}	},	-- シェリル
--	{	SID=PY_GRA,	ARK="skill_gra",	VID={1720,1730,1740,2040}	},	-- グレイス
}

local function PlayUseSkillEvent( sid )
	local ark_list = SKILL_ARK_LIST
	for idx = 1, #ark_list do
--print( "発動です" )
		if( sid == ark_list[idx].SID )then
			local chapter = GetCurChapter() * 10
			local section = GetCurSection()
			local c_s = chapter + section
			if( sys_info[SYS_INFO_ROUND] == 1 and	-- 1週目
				c_s <= 22 and	-- 2章2節以下
				GetPPID( sid ) == PO_MIN )then	-- ミーナ
--print( "歌えないミーナです" )
				BattleSpeak(sid, { 1740, 1910, 2030, 2040 }, FACE_LEFT)
				return true
			end
			if( ark_list[idx].VID )then
				BattleSpeak(sid, ark_list[idx].VID, FACE_LEFT)	-- 追加スキル発動
			else
				BattleSpeak(sid, { 1720, 1730, 1740 }, FACE_LEFT)	-- 追加スキル発動
			end
			if( GetPPID( sid ) == PF_RNK )then	-- ランカの時のみ
				EQCreateArk( ark_list[idx].ARK )
				BattleSpeak(sid, 1920, FACE_LEFT)	-- キラッ☆
				DeleteSpeak()
				EQWaitArk()
				EQDeleteArk()
				EQWaitArk()
			else
				DeleteSpeak()
				EQCreateArk( ark_list[idx].ARK )
				EQWaitArk()
				EQDeleteArk()
				EQWaitArk()
			end
			return true
		end
	end
	return false
end

function PLAYER_UCSKL(arg)

	if(IsEQBusy() == false)then
		local sid = obj_info[arg.this].SID
		if(sid ~= -1 )then	-- サポートが健在か？
--			EQFace(arg.this, FACE_NORMAL, FACE_RIGHT)	-- （顔絵を同時に出す）
			if( PlayUseSkillEvent( sid ) == false )then
				BattleSpeak(sid, { 1720, 1730, 1740 }, FACE_LEFT)	-- 追加スキル発動
				DeleteSpeak()
			end
		end
	end
	
end

function PLAYER_UASKL(arg)

	if(IsEQBusy() == false)then
		BattleSpeak(arg.this, { 1720, 1730, 1740 } )	-- オートスキル発動
		DeleteSpeak()
	end

end


--[[ =================================================================
	キャラ固有イベント台詞
================================================================= --]]

-- キャラ固有ボイスID
FRIEND_VOICE_TABLE = {
	{ MY_PVID=PO_RIO, THIS_PVID=PO_AIS, HP50_VID=3060, HP00_VID=3090, PRAISE_VID=3120},	-- リオン → アイシャ
	{ MY_PVID=PO_RIO, THIS_PVID=PO_MIN, HP50_VID=3070, HP00_VID=3100, PRAISE_VID=3130},	-- リオン → ミーナ
	{ MY_PVID=PO_RIO, THIS_PVID=PO_ROD, HP50_VID=3080, HP00_VID=3110, PRAISE_VID=3140},	-- リオン → ロッド
	{ MY_PVID=PO_AIS, THIS_PVID=PO_RIO, HP50_VID=3060, HP00_VID=3090, PRAISE_VID=3120},	-- アイシャ → リオン
	{ MY_PVID=PO_AIS, THIS_PVID=PO_MIN, HP50_VID=3070, HP00_VID=3100, PRAISE_VID=3130},	-- アイシャ → ミーナ
	{ MY_PVID=PO_AIS, THIS_PVID=PO_MEI, HP50_VID=3080, HP00_VID=3110, PRAISE_VID=3140},	-- アイシャ → リーロン
	{ MY_PVID=PO_MIN, THIS_PVID=PO_RIO, HP50_VID=3060, HP00_VID=3090, PRAISE_VID=3120},	-- ミーナ → リオン
	{ MY_PVID=PO_MIN, THIS_PVID=PO_AIS, HP50_VID=3070, HP00_VID=3100, PRAISE_VID=3130},	-- ミーナ → アイシャ
	{ MY_PVID=PO_MIN, THIS_PVID=PF_ALT, HP50_VID=3080, HP00_VID=3110, PRAISE_VID=3140},	-- ミーナ → アルト
	{ MY_PVID=PO_ROD, THIS_PVID=PO_RIO, HP50_VID=3060, HP00_VID=3090, PRAISE_VID=3120},	-- ロッド → リオン
	{ MY_PVID=PO_ROD, THIS_PVID=PO_MIN, HP50_VID=3070, HP00_VID=3100, PRAISE_VID=3130},	-- ロッド → ミーナ
	{ MY_PVID=PO_ROD, THIS_PVID=PO_AIS, HP50_VID=3080, HP00_VID=3110, PRAISE_VID=3140},	-- ロッド → アイシャ
	{ MY_PVID=PO_MEI, THIS_PVID=PO_RIO, HP50_VID=3060, HP00_VID=3090, PRAISE_VID=3120},	-- リーロン → リオン
	{ MY_PVID=PO_MEI, THIS_PVID=PO_MIN, HP50_VID=3070, HP00_VID=3100, PRAISE_VID=3130},	-- リーロン → ミーナ
	{ MY_PVID=PO_MEI, THIS_PVID=PO_AIS, HP50_VID=3080, HP00_VID=3110, PRAISE_VID=3140},	-- リーロン → アイシャ
	{ MY_PVID=PO_GNS, THIS_PVID=PO_RIO, HP50_VID=3060, HP00_VID=3090, PRAISE_VID=3120},	-- ガネス → リオン
	{ MY_PVID=PO_GNS, THIS_PVID=PZ_QMJ, HP50_VID=3070, HP00_VID=3100, PRAISE_VID=3130},	-- ガネス → カムジン
	{ MY_PVID=PO_GNS, THIS_PVID=PO_AIS, HP50_VID=3080, HP00_VID=3110, PRAISE_VID=3140},	-- ガネス → アイシャ
	{ MY_PVID=PA_SIN, THIS_PVID=PO_RIO, HP50_VID=3060, HP00_VID=3090, PRAISE_VID=3120},	-- シン → リオン
	{ MY_PVID=PA_SAR, THIS_PVID=PO_RIO, HP50_VID=3060, HP00_VID=3090, PRAISE_VID=3120},	-- サラ → リオン
	{ MY_PVID=PA_SAR, THIS_PVID=PA_SIN, HP50_VID=3070, HP00_VID=3100, PRAISE_VID=3130},	-- サラ → シン
	{ MY_PVID=PA_MAO, THIS_PVID=PO_RIO, HP50_VID=3060, HP00_VID=3090, PRAISE_VID=3120},	-- マオ → リオン
	{ MY_PVID=PA_MAO, THIS_PVID=PA_SIN, HP50_VID=3070, HP00_VID=3100, PRAISE_VID=3130},	-- マオ → シン
	{ MY_PVID=PH_NOR, THIS_PVID=PO_RIO, HP50_VID=3060, HP00_VID=3090, PRAISE_VID=3120},	-- ノーラ → リオン
	{ MY_PVID=PH_NOR, THIS_PVID=PH_DDI, HP50_VID=3070, HP00_VID=3100, PRAISE_VID=3130},	-- ノーラ → イワノフ
	{ MY_PVID=PH_DDI, THIS_PVID=PO_RIO, HP50_VID=3060, HP00_VID=3090, PRAISE_VID=3120},	-- イワノフ → リオン
	{ MY_PVID=PH_DDI, THIS_PVID=PH_NOR, HP50_VID=3070, HP00_VID=3100, PRAISE_VID=3130},	-- イワノフ → ノーラ
	{ MY_PVID=PS_HIK, THIS_PVID=PO_RIO, HP50_VID=3060, HP00_VID=3090, PRAISE_VID=3120},	-- 一条 → リオン
	{ MY_PVID=PS_HIK, THIS_PVID=P7_MAX, HP50_VID=3070, HP00_VID=3100, PRAISE_VID=3130},	-- 一条 → マックス
	{ MY_PVID=PS_HIK, THIS_PVID=P7_MIL, HP50_VID=3080, HP00_VID=3110, PRAISE_VID=3140},	-- 一条 → ミリア
	{ MY_PVID=PS_LYN, THIS_PVID=PO_RIO, HP50_VID=3060, HP00_VID=3090, PRAISE_VID=3120},	-- ミンメイ → リオン
	{ MY_PVID=PS_LYN, THIS_PVID=PS_HIK, HP50_VID=3070, HP00_VID=3100, PRAISE_VID=3130},	-- ミンメイ → 一条
	{ MY_PVID=PZ_QMJ, THIS_PVID=PO_RIO, HP50_VID=3060, HP00_VID=3090, PRAISE_VID=3120},	-- カムジン → リオン
	{ MY_PVID=PZ_QMJ, THIS_PVID=PO_GNS, HP50_VID=3070, HP00_VID=3100, PRAISE_VID=3130},	-- カムジン → ガネス
	{ MY_PVID=PP_ISM, THIS_PVID=PO_RIO, HP50_VID=3060, HP00_VID=3090, PRAISE_VID=3120},	-- イサム → リオン
	{ MY_PVID=PP_ISM, THIS_PVID=PX_GLD, HP50_VID=3070, HP00_VID=3100, PRAISE_VID=3130},	-- イサム → ガルド
	{ MY_PVID=PX_GLD, THIS_PVID=PO_RIO, HP50_VID=3060, HP00_VID=3090, PRAISE_VID=3120},	-- ガルド → リオン
	{ MY_PVID=PX_GLD, THIS_PVID=PP_ISM, HP50_VID=3070, HP00_VID=3100, PRAISE_VID=3130},	-- ガルド → イサム
	{ MY_PVID=PX_GLD, THIS_PVID=PY_BLR, HP50_VID=3080, HP00_VID=3110, PRAISE_VID=3140},	-- ガルド → ブレラ
	{ MY_PVID=PP_MYU, THIS_PVID=PO_RIO, HP50_VID=3060, HP00_VID=3090, PRAISE_VID=3120},	-- ミュン → リオン
	{ MY_PVID=PP_MYU, THIS_PVID=PP_ISM, HP50_VID=3070, HP00_VID=3100, PRAISE_VID=3130},	-- ミュン → イサム
	{ MY_PVID=PP_MYU, THIS_PVID=PX_GLD, HP50_VID=3080, HP00_VID=3110, PRAISE_VID=3140},	-- ミュン → ガルド
	{ MY_PVID=PX_SRA, THIS_PVID=PO_RIO, HP50_VID=3060, HP00_VID=3090, PRAISE_VID=3120},	-- シャロン → リオン
	{ MY_PVID=PX_SRA, THIS_PVID=PP_ISM, HP50_VID=3070, HP00_VID=3100, PRAISE_VID=3130},	-- シャロン → イサム
	{ MY_PVID=PX_SRA, THIS_PVID=P7_NKB, HP50_VID=3080, HP00_VID=3110, PRAISE_VID=3140},	-- シャロン → バサラ
	{ MY_PVID=P7_NKB, THIS_PVID=PO_RIO, HP50_VID=3060, HP00_VID=3090, PRAISE_VID=3120},	-- バサラ → リオン
	{ MY_PVID=P7_NKB, THIS_PVID=P7_MLN, HP50_VID=3070, HP00_VID=3100, PRAISE_VID=3130},	-- バサラ → ミレーヌ
	{ MY_PVID=P7_NKB, THIS_PVID=P7_GAM, HP50_VID=3080, HP00_VID=3110, PRAISE_VID=3140},	-- バサラ → ガムリン
	{ MY_PVID=P7_MLN, THIS_PVID=PO_RIO, HP50_VID=3060, HP00_VID=3090, PRAISE_VID=3120},	-- ミレーヌ → リオン
	{ MY_PVID=P7_MLN, THIS_PVID=P7_NKB, HP50_VID=3070, HP00_VID=3100, PRAISE_VID=3130},	-- ミレーヌ → バサラ
	{ MY_PVID=P7_MLN, THIS_PVID=P7_GAM, HP50_VID=3080, HP00_VID=3110, PRAISE_VID=3140},	-- ミレーヌ → ガムリン
	{ MY_PVID=P7_GAM, THIS_PVID=PO_RIO, HP50_VID=3060, HP00_VID=3090, PRAISE_VID=3120},	-- ガムリン → リオン
	{ MY_PVID=P7_GAM, THIS_PVID=P7_NKB, HP50_VID=3070, HP00_VID=3100, PRAISE_VID=3130},	-- ガムリン → バサラ
	{ MY_PVID=P7_GAM, THIS_PVID=P7_MLN, HP50_VID=3080, HP00_VID=3110, PRAISE_VID=3140},	-- ガムリン → ミレーヌ
	{ MY_PVID=P7_MAX, THIS_PVID=PO_RIO, HP50_VID=3060, HP00_VID=3090, PRAISE_VID=3120},	-- マックス → リオン
	{ MY_PVID=P7_MAX, THIS_PVID=P7_MLN, HP50_VID=3070, HP00_VID=3100, PRAISE_VID=3130},	-- マックス → ミレーヌ
	{ MY_PVID=P7_MAX, THIS_PVID=P7_MIL, HP50_VID=3080, HP00_VID=3110, PRAISE_VID=3140},	-- マックス → ミリア
	{ MY_PVID=P7_MIL, THIS_PVID=PO_RIO, HP50_VID=3060, HP00_VID=3090, PRAISE_VID=3120},	-- ミリア → リオン
	{ MY_PVID=P7_MIL, THIS_PVID=P7_MAX, HP50_VID=3070, HP00_VID=3100, PRAISE_VID=3130},	-- ミリア → マックス
	{ MY_PVID=P7_MIL, THIS_PVID=PF_KLN, HP50_VID=3080, HP00_VID=3110, PRAISE_VID=3140},	-- ミリア → クラン（大）
	{ MY_PVID=P7_MIL, THIS_PVID=PF_KLM, HP50_VID=3080, HP00_VID=3110, PRAISE_VID=3140},	-- ミリア → クラン（小）
	{ MY_PVID=PF_ALT, THIS_PVID=PO_RIO, HP50_VID=3060, HP00_VID=3090, PRAISE_VID=3120},	-- アルト → リオン
	{ MY_PVID=PF_ALT, THIS_PVID=PF_MCL, HP50_VID=3070, HP00_VID=3100, PRAISE_VID=3130},	-- アルト → ミハエル
	{ MY_PVID=PF_ALT, THIS_PVID=PF_LUK, HP50_VID=3080, HP00_VID=3110, PRAISE_VID=3140},	-- アルト → ルカ
	{ MY_PVID=PF_MCL, THIS_PVID=PO_RIO, HP50_VID=3060, HP00_VID=3090, PRAISE_VID=3120},	-- ミハエル → リオン
	{ MY_PVID=PF_MCL, THIS_PVID=PF_ALT, HP50_VID=3070, HP00_VID=3100, PRAISE_VID=3130},	-- ミハエル → アルト
	{ MY_PVID=PF_MCL, THIS_PVID=PF_LUK, HP50_VID=3080, HP00_VID=3110, PRAISE_VID=3140},	-- ミハエル → ルカ
	{ MY_PVID=PF_LUK, THIS_PVID=PO_RIO, HP50_VID=3060, HP00_VID=3090, PRAISE_VID=3120},	-- ルカ → リオン
	{ MY_PVID=PF_LUK, THIS_PVID=PF_ALT, HP50_VID=3070, HP00_VID=3100, PRAISE_VID=3130},	-- ルカ → アルト
	{ MY_PVID=PF_LUK, THIS_PVID=PF_MCL, HP50_VID=3080, HP00_VID=3110, PRAISE_VID=3140},	-- ルカ → ミハエル
	{ MY_PVID=PF_OZM, THIS_PVID=PO_RIO, HP50_VID=3060, HP00_VID=3090, PRAISE_VID=3120},	-- オズマ → リオン
	{ MY_PVID=PF_OZM, THIS_PVID=PF_ALT, HP50_VID=3070, HP00_VID=3100, PRAISE_VID=3130},	-- オズマ → アルト
	{ MY_PVID=PF_OZM, THIS_PVID=P7_NKB, HP50_VID=3080, HP00_VID=3110, PRAISE_VID=3140},	-- オズマ → バサラ
	{ MY_PVID=PF_KLN, THIS_PVID=PO_RIO, HP50_VID=3060, HP00_VID=3090, PRAISE_VID=3120},	-- クラン（大） → リオン
	{ MY_PVID=PF_KLN, THIS_PVID=PF_MCL, HP50_VID=3070, HP00_VID=3100, PRAISE_VID=3130},	-- クラン（大） → ミハエル
	{ MY_PVID=PF_KLN, THIS_PVID=P7_MIL, HP50_VID=3080, HP00_VID=3110, PRAISE_VID=3140},	-- クラン（大） → ミリア
	{ MY_PVID=PF_KLM, THIS_PVID=PO_RIO, HP50_VID=3060, HP00_VID=3090, PRAISE_VID=3120},	-- クラン（小） → リオン
	{ MY_PVID=PF_KLM, THIS_PVID=PF_MCL, HP50_VID=3070, HP00_VID=3100, PRAISE_VID=3130},	-- クラン（小） → ミハエル
	{ MY_PVID=PF_KLM, THIS_PVID=P7_MIL, HP50_VID=3080, HP00_VID=3110, PRAISE_VID=3140},	-- クラン（小） → ミリア
	{ MY_PVID=PF_JEF, THIS_PVID=PO_RIO, HP50_VID=3060, HP00_VID=3090, PRAISE_VID=3120},	-- ジェフリー → リオン
	{ MY_PVID=PF_JEF, THIS_PVID=PF_OZM, HP50_VID=3070, HP00_VID=3100, PRAISE_VID=3130},	-- ジェフリー → オズマ
	{ MY_PVID=PF_JEF, THIS_PVID=P7_MAX, HP50_VID=3080, HP00_VID=3110, PRAISE_VID=3140},	-- ジェフリー → マックス
	{ MY_PVID=PY_BLR, THIS_PVID=PO_RIO, HP50_VID=3060, HP00_VID=3090, PRAISE_VID=3120},	-- ブレラ → リオン
	{ MY_PVID=PY_BLR, THIS_PVID=PF_ALT, HP50_VID=3070, HP00_VID=3100, PRAISE_VID=3130},	-- ブレラ → アルト
	{ MY_PVID=PY_BLR, THIS_PVID=PX_GLD, HP50_VID=3080, HP00_VID=3110, PRAISE_VID=3140},	-- ブレラ → ガルド
	{ MY_PVID=PF_RNK, THIS_PVID=PO_RIO, HP50_VID=3060, HP00_VID=3090, PRAISE_VID=3120},	-- ランカ → リオン
	{ MY_PVID=PF_RNK, THIS_PVID=PF_ALT, HP50_VID=3070, HP00_VID=3100, PRAISE_VID=3130},	-- ランカ → アルト
	{ MY_PVID=PF_RNK, THIS_PVID=PF_OZM, HP50_VID=3080, HP00_VID=3110, PRAISE_VID=3140},	-- ランカ → オズマ
	{ MY_PVID=PF_SHE, THIS_PVID=PO_RIO, HP50_VID=3060, HP00_VID=3090, PRAISE_VID=3120},	-- シェリル → リオン
	{ MY_PVID=PF_SHE, THIS_PVID=PF_ALT, HP50_VID=3070, HP00_VID=3100, PRAISE_VID=3130},	-- シェリル → アルト
	{ MY_PVID=PF_SHE, THIS_PVID=PO_MIN, HP50_VID=3080, HP00_VID=3110, PRAISE_VID=3140},	-- シェリル → ミーナ
	{ MY_PVID=PY_GRA, THIS_PVID=PO_RIO, HP50_VID=3060, HP00_VID=3090, PRAISE_VID=3120},	-- グレイス → リオン
	{ MY_PVID=PY_GRA, THIS_PVID=PY_BLR, HP50_VID=3070, HP00_VID=3100, PRAISE_VID=3130},	-- グレイス → ブレラ
	{ MY_PVID=PY_GRA, THIS_PVID=PX_GLD, HP50_VID=3080, HP00_VID=3110, PRAISE_VID=3140},	-- グレイス → ガルド
	{ MY_PVID=PS_MIS, THIS_PVID=PO_RIO, HP50_VID=3060, HP00_VID=3090, PRAISE_VID=3120},	-- 未沙 → リオン
	{ MY_PVID=PS_MIS, THIS_PVID=PS_HIK, HP50_VID=3070, HP00_VID=3100, PRAISE_VID=3130},	-- 未沙 → 一条
}

function TalkUniqueVoice( unit1, unit2, fieldname, pos )

	if( unit1 == nil or unit2 == nil )then
		return false
	end

	local len = #FRIEND_VOICE_TABLE
	for idx = 1, len do
		local list = FRIEND_VOICE_TABLE[idx]
		if(GetPVID(unit1) == list.MY_PVID and GetPVID(unit2) == list.THIS_PVID)then
			if(pos)then
				BattleSpeak(unit1, list[fieldname], pos)
			else
				BattleSpeak( unit1, list[fieldname])
			end
			return true
		end
	end
	return false
	
end

function TalkUniqueFriendHP50Voice( unit1, unit2, pos )
	return(TalkUniqueVoice( unit1, unit2, "HP50_VID", pos ))
end

function TalkUniqueFriendHP00Voice( unit1, unit2, pos )
	return(TalkUniqueVoice( unit1, unit2, "HP00_VID", pos ))
end

function TalkUniquePraiseVoice( unit1, unit2 )
	return(TalkUniqueVoice( unit1, unit2, "PRAISE_VID" ))
end

--[[ =================================================================
	上官台詞チェック
================================================================= --]]
SUPERIOR_TABLE = {
	{ PPID=PO_RIO, SUPERIOR_LIST={ P7_MAX, P7_MIL, PF_OZM, PF_JEF } },
	{ PPID=PO_AIS, SUPERIOR_LIST={ P7_MAX, P7_MIL, PF_OZM, PF_JEF } },
	{ PPID=PO_MIN, SUPERIOR_LIST={ PO_MEI, PO_GNS, PO_ROD, PO_USO, PA_SIN, PA_SAR, PH_NOR, PH_DDI, PS_HIK, PS_MIS, PZ_QMJ, PP_ISM, PX_GLD, PP_MYU, PX_SRA, P7_NKB, P7_MLN, P7_GAM, P7_MAX, P7_MIL, PF_ALT, PF_MCL, PF_LUK, PF_OZM, PF_KLN, PF_JEF, PY_BLR, PF_SHE, PY_GRA } },
	{ PPID=PO_MEI, SUPERIOR_LIST={ P7_MAX, P7_MIL, PF_JEF } },
	{ PPID=PO_GNS, SUPERIOR_LIST={ PZ_QMJ } },
	{ PPID=PO_ROD, SUPERIOR_LIST={ PO_USO } },
--	{ PPID=PO_USO, SUPERIOR_LIST={  } },
	{ PPID=PA_SIN, SUPERIOR_LIST={ PO_USO, P7_MAX, P7_MIL, PF_OZM, PF_JEF } },
	{ PPID=PA_SAR, SUPERIOR_LIST={ P7_MAX, P7_MIL, PF_OZM, PF_KLN, PF_JEF } },
	{ PPID=PA_MAO, SUPERIOR_LIST={ P7_MAX, P7_MIL, PF_OZM, PF_KLN, PF_JEF } },
--	{ PPID=PH_NOR, SUPERIOR_LIST={  } },
--	{ PPID=PH_DDI, SUPERIOR_LIST={  } },
	{ PPID=PS_HIK, SUPERIOR_LIST={ PF_OZM, PF_JEF } },
	{ PPID=PS_LYN, SUPERIOR_LIST={ P7_MAX, P7_MIL, PF_OZM, PF_JEF } },
	{ PPID=PS_MIS, SUPERIOR_LIST={ P7_MAX, P7_MIL, PF_OZM, PF_JEF } },
--	{ PPID=PZ_QMJ, SUPERIOR_LIST={  } },
	{ PPID=PP_ISM, SUPERIOR_LIST={ PS_HIK, P7_MAX, P7_MIL, PF_OZM, PF_JEF } },
	{ PPID=PX_GLD, SUPERIOR_LIST={ PS_HIK, P7_MAX, P7_MIL, PF_OZM, PF_JEF } },
	{ PPID=PP_MYU, SUPERIOR_LIST={ P7_MAX, P7_MIL, PF_OZM, PF_JEF } },
--	{ PPID=PX_SRA, SUPERIOR_LIST={  } },
--	{ PPID=P7_NKB, SUPERIOR_LIST={  } },
	{ PPID=P7_MLN, SUPERIOR_LIST={ PF_OZM, PF_JEF } },
	{ PPID=P7_GAM, SUPERIOR_LIST={ PS_HIK, P7_MAX, P7_MIL, PF_OZM, PF_JEF } },
	{ PPID=P7_MAX, SUPERIOR_LIST={ PF_JEF } },
	{ PPID=P7_MIL, SUPERIOR_LIST={ PF_JEF } },
	{ PPID=PF_ALT, SUPERIOR_LIST={ PS_HIK, P7_MAX, P7_MIL, PF_OZM, PF_JEF } },
	{ PPID=PF_MCL, SUPERIOR_LIST={ PO_AIS, PO_MEI, PA_SAR, PA_MAO, PH_NOR, PS_LYN, PS_MIS, PP_ISM, PX_GLD, PP_MYU, P7_MAX, P7_MIL, PF_OZM, PF_JEF, PY_GRA } },
	{ PPID=PF_LUK, SUPERIOR_LIST={ PO_ROD, PO_USO, PA_SIN, PH_NOR, PH_DDI, PS_HIK, PS_MIS, PP_ISM, PX_GLD, PP_MYU, PX_SRA, P7_NKB, P7_GAM, P7_MAX, P7_MIL, PF_OZM, PF_KLN, PF_JEF, PY_BLR, PY_GRA } },
	{ PPID=PF_OZM, SUPERIOR_LIST={ P7_NKB, P7_MAX, P7_MIL, PF_JEF } },
	{ PPID=PF_KLN, SUPERIOR_LIST={ P7_MAX, P7_MIL, PF_JEF } },
	{ PPID=PF_JEF, SUPERIOR_LIST={ PS_HIK, PS_MIS, P7_MAX, P7_MIL, PF_OZM, PF_JEF } },
	{ PPID=PY_BLR, SUPERIOR_LIST={ PX_GLD, P7_MAX, P7_MIL, PF_JEF, PF_SHE, PY_GRA } },
	{ PPID=PF_RNK, SUPERIOR_LIST={ PO_RIO, PO_AIS, PO_MEI, PO_GNS, PO_ROD, PO_USO, PA_SIN, PA_SAR, PH_NOR, PH_DDI, PS_HIK, PS_LYN, PS_MIS, PZ_QMJ, PP_ISM, PX_GLD, PP_MYU, PX_SRA, P7_NKB, P7_MLN, P7_GAM, P7_MAX, P7_MIL, PF_KLN, PF_JEF, PF_SHE, PY_GRA } },
	{ PPID=PF_SHE, SUPERIOR_LIST={ P7_MAX, P7_MIL, PF_JEF } },
	{ PPID=PY_GRA, SUPERIOR_LIST={ P7_MAX, P7_MIL, PF_JEF } },
}

-- 上官チェック（unit2がunit1の上官か？）
function IsSuperior( unit1, unit2 )

	if( unit1 == nil or unit2 == nil )then
		return false
	end

	local su_table = SUPERIOR_TABLE
	local ppid
	local su_list
	for i = 1, #su_table do
		ppid = su_table[i].PPID
		if( GetPPID( unit1 ) == ppid )then
			su_list = su_table[i].SUPERIOR_LIST
			for j = 1, #su_list do
				if( GetPPID( unit2 ) == su_list[j] )then
					return true
				end
			end
		end
	end
	return false
end

