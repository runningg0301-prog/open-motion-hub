"""Enrich locally imported motions, retaining every original ID under a canonical clip."""
from collections import defaultdict
from pathlib import Path
import re,json
ACTORS="""愤怒指向 生气 凶狠转开心行走 坐姿欢呼 攀爬梯子 攀至梯顶 蹲姿起身 哭泣 失望 站姿喝水 兴奋 跌落 从地上起身 开心待机 开心行走 开心庆祝 开会交谈·女 开会交谈·男 向下跳落 鲤鱼打挺 向左轴转 划船 疼痛反应 祈祷 快速正式鞠躬 快速随意鞠躬 遭到拒绝 悲伤待机 悲伤行走 萨尔萨舞 桑巴舞 受到惊吓 高处翻找文件 握手·甲 握手·乙 坐姿指向 坐姿生气 坐姿鼓掌 坐姿发愣 坐姿不赞同 坐姿难以置信 坐姿躲闪 坐姿喝水 坐姿待机 坐姿大笑 坐姿揉手臂 坐姿交谈 坐姿竖拇指 坐姿庆祝胜利 坐姿喊叫 站起身 站姿争吵 站姿竖拇指 站姿转蹲姿 起身站立 开始爬梯 驱赶飞虫 摆荡落地 服药 饮水机旁聊天 站姿打电话 边打电话边踱步 站姿交谈 耳语说秘密 极度恐惧 掷骰子 拎购物袋行走 大声叫喊""".split()
ENGLISH="""Angry Point|Angry|Brutal To Happy Walking|Cheering While Sitting|Climbing Ladder|Climbing To Top|Crouch To Stand|Crying|Disappointed|Drinking|Excited|Falling|Getting Up|Happy Idle|Happy Walk|Happy|Having A Meeting, Female|Having A Meeting, Male|Jumping Down|Kip Up|Left Pivot|Paddling|Pain Gesture|Praying|Quick Formal Bow|Quick Informal Bow|Rejected|Sad Idle|Sad Walk|Salsa Dancing|Samba Dancing|Scared|Searching Files High|Shaking Hands 1|Shaking Hands 2|Sitting And Pointing|Sitting Angry|Sitting Clap|Sitting Dazed|Sitting Disapproval|Sitting Disbelief|Sitting Dodges|Sitting Drinking|Sitting Idle|Sitting Laughing|Sitting Rubbing Arm|Sitting Talking|Sitting Thumbs Up|Sitting Victory|Sitting Yell|Stand Up|Standing Arguing|Standing Thumbs Up|Standing To Crouched|Standing Up|Start Climbing Ladder|Swatting Bugs|Swing To Land|Taking A Pill|Talking At Watercooler|Talking On Phone|Talking Phone Pacing|Talking|Telling A Secret|Terrified|Throwing Dice|Walking With Shopping Bag|Yelling""".split('|')
assert len(ENGLISH)==len(ACTORS)
EXACT=dict(zip(ENGLISH,ACTORS))
for s in [
 ('look away gesture|dismissing gesture|weight shift|sarcastic head nod|shaking head no|head nod yes|being cocky|annoyed head shake|hard head nod|angry gesture|happy hand gesture|acknowledging|lengthy head nod|thoughtful head shake|relieved sigh','移开视线 摆手拒绝 转移重心 讽刺地点头 摇头否定 点头同意 傲慢姿态 不耐烦摇头 用力点头 愤怒手势 高兴手势 示意收到 缓慢点头 若有所思地摇头 如释重负叹气'),
 ('box idle|box walk arc|box turn|kneeling idle|dig and plant seeds|pull plant|plant tree|plant a plant|holding idle|holding walk|holding turn left|holding turn right|watering|pick fruit|cow milking|wheelbarrow idle|wheelbarrow walk|wheelbarrow walk turn|wheelbarrow dump','抱箱待机 抱箱弧线行走 抱箱转身 跪姿待机 挖土播种 拔出植株 种树 栽种植物 持物待机 持物行走 持物左转 持物右转 浇水 采摘果实 挤牛奶 扶独轮车待机 推独轮车行走 推独轮车转弯 独轮车倾倒卸货'),
 ('throw in|receive soccerball|kick up soccerball|kick soccerball|kneeing soccerball|header soccerball|stall soccerball|soccer penalty kick|soccer tackle|soccer trip|scissor kick|goalkeeper scoop|goalkeeper body block|goalkeeper placing ball|goalkeeper overhand throw|goalkeeper drop kick|goalkeeper diving save','掷界外球 接球 挑球 踢球 膝盖颠球 头球 停球 罚点球 铲球 绊倒 剪刀脚射门 门将低位捞球 门将身体挡球 门将放球 门将手抛球 门将凌空开球 门将飞身扑救'),
 ('armada|au|bencao|esquiva|ginga|martelo|meia lua de compasso|rasteira|macaco side|samba dancing|gangnam style|skinning test|back flip to uppercut','旋身摆踢 侧手翻 正蹬 闪避 摇摆步 横踢 俯身旋踢 扫腿 侧后翻 桑巴舞 骑马舞 蒙皮测试 后空翻接上勾拳')]:
 EXACT.update(dict(zip(s[0].split('|'),s[1].split())))
WORDS=dict(x.split(':') for x in """standing:站姿 sword:剑 walk:行走 idle:待机 right:右 left:左 turn:转身 run:跑步 forward:向前 great:大 shield:盾 attack:攻击 backward:后退 crouching:蹲姿 zombie:丧尸 jump:跳跃 strafe:侧移 breakdance:霹雳舞 mutant:变异人 1h:单手 2h:双手 to:转 death:倒地身亡 back:后方 from:来自 goalkeeper:门将 magic:魔法 injured:受伤 react:受击 walking:行走 sprint:冲刺 block:格挡 crouch:蹲姿 unarmed:徒手 melee:近战 running:跑动 kick:踢击 aim:瞄准 soccerball:足球 up:起 arc:弧线 slash:挥砍 drunk:醉酒 stand:站立 uprock:摇摆步 front:正面 large:重度 ver:式 jog:慢跑 var:变式 ginga:摇摆步 impact:受击 head:头部 backwards:后退 headshot:头部受击 cover:掩体 freeze:定格 footwork:步法 esquiva:闪避 draw:拔出 spell:法术 cast:释放 looking:观察 soccer:足球 jumping:跳起 nod:点头 land:落地 area:范围 dodge:闪避 aiming:瞄准 catch:接球 diagonal:斜向 stop:急停 landing:落地 ending:收势 flair:全旋 ready:准备 capoeira:卡波耶拉 au:侧手翻 chapa:侧踢 sideways:侧向 dying:倒下 blocking:格挡 casting:施法 transition:过渡 equip:装备 fall:下落 loop:循环 disarm:收起 combo:连击 body:身体 tackle:铲球 falling:下落 hard:重 crouched:蹲姿 sneaking:潜行 sneak:潜行 ground:地面 end:结束 start:起步 armada:回旋踢 giratoria:旋转 martelo:横踢 queshada:摆腿 rasteira:扫腿 swiping:挥爪 breathing:呼吸 flexing:绷紧 muscles:肌肉 punch:出拳 kneeling:跪姿 high:高位 power:蓄力 two:双 handed:手持 arrow:箭 overdraw:满弓 recoil:后坐 punching:出拳 kicking:踢腿 reaction:反应 hit:受击 kneel:跪下 bow:弓 underarm:腋下 over:越过 shoulder:肩 taunt:挑衅 down:下落 sheath:收剑 crawl:爬行 biting:撕咬 sidestep:侧步 throw:抛球 directing:指挥 roll:翻滚 brooklyn:布鲁克林 crossleg:交叉腿 freezes:定格 swipes:扫腿 role:转身 bencao:正蹬 macaco:后翻 side:侧向 roaring:咆哮 slide:滑步 spin:旋转 stumble:踉跄 wave:挥手 hurting:痛苦 standard:标准 headbutt:头撞 stumbling:踉跄 agonizing:痛苦 scratch:抓挠 dive:扑身 examine:检查 backhand:反手 downward:下劈 horizontal:横向 low:低位 gut:腹部 battlecry:战吼 chest:胸口 thump:捶打 neck:颈部 bite:咬击 scream:尖叫 scoop:捞球 pass:传球 miss:扑空 offensive:进攻 strike:击打 foward:向前 fallen:倒地 rifle:步枪 toss:投掷 grenade:手雷 reloading:换弹 turning:转身 degrees:度 firing:开火 pistol:手枪""".split())
EXACT.update({
'Petting Animal':'抚摸动物','Laying Idle':'躺卧待机','Reaching Out':'伸手够取','Strong Gesture':'展示力量','Waving':'挥手打招呼','Injured Idle':'受伤待机','Shake Fist':'挥拳示威','Shaking It Off':'抖动身体','Hanging Idle':'悬挂待机','Pouting':'撅嘴不满','Waving Gesture':'挥手示意','Standing W_Briefcase Idle':'拎公文包站立','Taunt Gesture':'挑衅手势','Pointing Gesture':'伸手指向','Salute':'敬礼','Beckoning':'招手示意过来','Thinking':'思考','Whatever Gesture':'无所谓手势','Old Man Idle':'老年人待机','Threatening':'威胁动作','Insult':'侮辱手势','Victory Idle':'胜利待机','Yawn':'打哈欠','Breathing Idle':'自然呼吸待机','Revealing Dice':'展示骰子','Crazy Gesture':'夸张手势','Thankful':'表达感谢','Neutral Idle':'自然待机','Hands Forward Gesture':'双手前伸','Defeat Idle':'失落待机','Head Gesture':'头部示意','Standing Idle':'站姿待机',
'Talking':'坐姿交谈·短','Having A Meeting, Female':'坐姿会议交谈·女','Having A Meeting, Male':'坐姿会议交谈·男','Talking At Watercooler':'站姿交谈·饮水机旁','Standing To Crouched':'站立转蹲下','Standing Up':'卧姿起身站立','Stand Up':'从地上站起','Sitting Drinking':'坐下喝水'
})
def kind(pack):
 for k,title,cat in [
 ('Gestures','手势','对话表演'),('Farming','农作','日常交互'),('Soccer','足球','运动训练'),('Breakdance','霹雳舞','舞蹈杂技'),('Capoeira','卡波耶拉','舞蹈杂技'),('Sword and Shield','剑盾','近战格挡'),('Great Sword','大剑','近战格挡'),('Melee Axe','战斧','近战格挡'),('Longbow','长弓','远程射击'),('Magic','施法','施法'),('Pistol','手枪','远程射击'),('Rifle','步枪','远程射击'),('Shooter','射击','远程射击'),('Zombie','丧尸','特殊角色'),('Creature','变异人','特殊角色'),('Drunk','醉酒','行走跑动'),('Injured','受伤','行走跑动'),('Female','女性','行走跑动'),('Male','男性','行走跑动'),('Locomotion','移动','行走跑动'),('Adventure','冒险','跳跃闪避'),('Free Test','综合','综合动作')]:
  if k.lower() in pack.lower():return title,cat
 return '单条表演','对话表演'
def translate(a,pack):
 en=a['en'];root=re.sub(r' \(\d+\)$','',en);v=en[len(root):]
 tag,cat=kind(pack)
 if pack=='Individual':
  if en.endswith('Idle') and 'Sitting' not in en and 'Laying' not in en and 'Hanging' not in en:cat='站立待机'
  elif re.search('Climbing|Paddling|Hanging',en):cat='游泳攀爬'
  elif re.search('Walking|Walk|Pivot',en):cat='行走跑动'
  elif re.search('Hands|Bow',en):cat='双人互动'
  elif re.search('Getting Up|Stand Up|Standing Up|Crouch|Kip Up',en):cat='坐卧起身'
  elif re.search('Pill|Phone|Drink|Bugs|Dice|Searching',en):cat='日常交互'
  elif 'Dancing' in en:cat='舞蹈杂技'
  elif re.search('Swing To|Falling|Jumping',en):cat='跳跃闪避'
 cn=EXACT.get(root)
 if not cn:
  lower=root.lower()
  if pack=='Individual':cn=en
  elif tag=='卡波耶拉' and not any(w in lower for w in ['ginga','esquiva','martelo','rasteira','armada','capoeira']):cn=root
  else:
   lower=lower.replace('sword and shield','剑盾').replace('great sword','大剑').replace('cast spell','施法').replace('magic area attack','范围施法').replace('magic attack','法术攻击').replace('power up','蓄力').replace('draw arrow','取箭').replace('turn left','左转').replace('turn right','右转').replace('stand up','起身').replace('walk back','后退行走').replace('run back','后退跑步').replace('wards','')
   cn=''.join(WORDS.get(x,x if x.isdigit() or not x.isascii() else '') for x in lower.replace('.','').replace('-',' ').split())
   cn=cn or en
 if pack!='Individual' and tag not in cn and tag not in ('农作','手势','综合','移动'):cn=tag+' · '+cn
 return cn+v,cat
def enriched(folder):
 groups=defaultdict(list)
 first=folder.parent/'primary_ids.json'
 preferred=set(json.loads(first.read_text())) if first.exists() else set()
 details=folder.parent/'clip_labels.json'
 labels=json.loads(details.read_text()) if details.exists() else {}
 for f in sorted(folder.glob('MX-*.json')):
  a=json.loads(f.read_text())
  groups[a.get('preview_sha256',a['id'])].append(a)
 for group in groups.values():
  group.sort(key=lambda a:(not (folder/(a['id']+'.fbx')).exists(),a['id'] not in preferred,not a.get('pack','').startswith('Pro '),a.get('pack')!='Individual',a['id']))
  a=group[0]
  packs=sorted(set(i.get('pack','Individual') for i in group))
  a['packs']=packs;a['aliases']=[i['id'] for i in group[1:]]
  a['cn'],a['category']=translate(a,a.get('pack','Individual'))
  if a['id'] in labels:
   a['cn'],a['category'],tags=labels[a['id']]
   a['keywords']+=' '+tags+' 第二批 本轮新增'
   a['batch']='第二批'
  if a['pose']:a['category']='静态姿势'
  if (folder/(a['id']+'.webp')).exists():a['thumb']='Private/Mixamo/'+a['id']+'.webp'
  words=[a['keywords'],*[' '.join(labels[o['id']]) for o in group if o['id'] in labels],*[o['en'] for o in group],*packs,*a['aliases'],*[kind(p)[0] for p in packs],*[i['en'] for i in group]]
  for k,v in [('交谈|聊天|耳语','说话 对话 谈话 表演'),('耳语','悄悄话 低语'),('行走|潜行','走路 步行'),('醉酒','喝醉 酒醉'),('愤怒|生气','发火 气愤'),('哭|悲伤','伤心 难过 哭泣'),('握手','打招呼 双人'),('电话','手机 接电话 打电话'),('单手法术|单手施法','单手施法'),('剑盾.*格挡','剑盾格挡'),('抱箱','搬箱子 搬运'),('蹲','蹲下'),('争吵','吵架 争论'),('会议','开会 会议 对话'),('挥手|招手','打招呼'),('打哈欠','困 疲惫'),('感谢','谢谢 道谢'),('握手','见面 社交'),('哭泣','流泪 哭'),('公文包','提包 上班 商务'),('饮水机','聊天'),('剑盾','剑与盾 盾牌'),('惊吓|恐惧','害怕 惊恐')]:
   if re.search(k,a['cn']):words.append(v)
  a['keywords']=' '.join(words)
  yield a
