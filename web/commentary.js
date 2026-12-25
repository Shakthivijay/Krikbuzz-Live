// Original, outcome-specific calls. Each row has English, Tamil and Hindi,
// then two pronunciation hints for devices with only an English voice.
const calls = {
  '0': ['Dot ball', 'டாட் பால்', 'डॉट बॉल', 'Dot ball', 'Dot ball'],
  '1': ['Single', 'ஒரு ரன்', 'एक रन', 'Oru run', 'Ek run'],
  '2': ['Two runs', 'ரெண்டு ரன்', 'दो रन', 'Rendu run', 'Do run'],
  '3': ['Three runs', 'மூணு ரன்', 'तीन रन', 'Moonu run', 'Teen run'],
  '4': ['Four!', 'பவுண்டரி!', 'चौका!', 'Boundary!', 'Chauka!'],
  '6': ['Six!', 'சிக்ஸர்!', 'छक्का!', 'Sixer!', 'Chhakka!'],
  W: ['Wicket!', 'விக்கெட்!', 'विकेट!', 'Wicket!', 'Wicket!'],
  Wd: ['Wide!', 'வைடு!', 'वाइड!', 'Wide!', 'Wide!']
}

const names = {
  Arun:['அருண்','अरुण'], Ravi:['ரவி','रवि'], Dev:['தேவ்','देव'], Jai:['ஜெய்','जय'],
  Rishi:['ரிஷி','ऋषि'], Sam:['சாம்','सैम'], Hari:['ஹரி','हरि'], Yusuf:['யூசுப்','यूसुफ़'],
  Ajay:['அஜய்','अजय'], Raj:['ராஜ்','राज'], Bala:['பாலா','बाला'], Aman:['அமன்','अमन'],
  Karan:['கரண்','करण'], Vir:['வீர்','वीर'], Ishan:['இஷான்','ईशान'], Rahul:['ராகுல்','राहुल'],
  Shiv:['ஷிவ்','शिव'], Nikhil:['நிகில்','निखिल'], Om:['ஓம்','ओम'], Arjun:['அர்ஜுன்','अर्जुन'],
  Aadi:['ஆதி','आदि'], Avi:['அவி','अवि']
}

const jokes = {
  '0': [
    ['Scoreboard’s on a tea break.', 'ஸ்கோர் போர்டு டீ குடிக்கப் போயிருக்கு!', 'स्कोरबोर्ड चाय पीने गया है!', 'Score board tea kudikka poyirukku!', 'Scoreboard chai peene gaya hai!'],
    ['Bat on silent mode.', 'பேட்டை சைலன்ட்ல போட்டது யாருப்பா?', 'बल्ला साइलेंट पर किसने डाला?', 'Bat silent la yaaru potta?', 'Balla silent par kisne daala?'],
    ['Even the runs are stuck in traffic.', 'ரன்னும் தி. நகர்ல மாட்டிக்கிச்சா?', 'रन भी ट्रैफिक में फँस गया क्या?', 'Runn um T Nagar la maattikichaa?', 'Run bhi traffic mein phas gaya kya?'],
    ['That run is still buffering.', 'ரன்னுக்கு மட்டும் சிக்னல் கிடைக்கல!', 'रन अभी भी बफ़र हो रहा है!', 'Runnukku mattum signal kedaikkala!', 'Run abhi bhi buffer ho raha hai!'],
    ['No charge for window shopping.', 'கடையெல்லாம் பார்த்தாச்சு, வாங்கல!', 'देखने के पैसे थोड़ी लगते हैं!', 'Kadaiyellaam paathaachu, vaangala!', 'Dekhne ke paise thodi lagte hain!'],
    ['Great news for the calculator. Nap time.', 'கணக்கு வாத்தியாருக்கு இன்னைக்கு லீவு!', 'कैलकुलेटर बोला, मैं सो जाऊँ?', 'Kanakku vaathiyaarukku innaikku leave!', 'Calculator bola, main so jaaun?'],
    ['The run request is pending approval.', 'ரன்னுக்கு மேனேஜர் ஓகே சொல்லல!', 'रन की फ़ाइल बॉस के पास है!', 'Runnukku manager okay sollala!', 'Run ki file boss ke paas hai!'],
    ['Fridge opened. Nothing taken.', 'ஃபிரிட்ஜைத் திறந்து பார்த்துட்டு மூடியாச்சு!', 'फ्रिज खोला, देखा, बंद कर दिया!', 'Fridge thirandhu paathuttu moodiyaachu!', 'Fridge khola, dekha, band kar diya!'],
    ['Someone unpause the runs, please.', 'ரிமோட்டு யார்கிட்ட? ப்ளே பண்ணுங்கப்பா!', 'रिमोट कहाँ है? प्ले दबाओ!', 'Remote yaar kitta? Play pannunga paa!', 'Remote kahaan hai? Play dabaao!'],
    ['Attendance marked. Work starts later.', 'அட்டெண்டன்ஸ் போட்டாச்சு, வேலை அப்புறம்!', 'हाज़िरी लग गई, काम बाद में!', 'Attendance pottaachu, velai apparam!', 'Haaziri lag gayi, kaam baad mein!'],
    ['Runs left us on read.', 'ப்ளூ டிக் வந்தாச்சு, ரிப்ளை வரல!', 'ब्लू टिक आ गया, जवाब नहीं!', 'Blue tick vandhaachu, reply varala!', 'Blue tick aa gaya, javaab nahin!'],
    ['That’s a very round number.', 'அடடா, தோசை மாதிரி வட்டமா ஒரு ஜீரோ!', 'गोलगप्पे जैसा गोल है ये ज़ीरो!', 'Dhosai maadhiri vattamaa oru zero!', 'Golgappe jaisa gol hai yeh zero!']
  ],
  '1': [
    ['My relationship status can relate.', 'சிங்கிள்னு சொன்னதும் ஏன் என்னைப் பாக்குறீங்க?', 'सिंगल सुनते ही मुझे क्यों देखा?', 'Single sonnaa enna yen paakkureenga?', 'Single sunte hi mujhe kyun dekha?'],
    ['One rupee saved is one run earned.', 'உண்டியல்ல இன்னொரு ரூபா விழுந்துச்சு!', 'गुल्लक में एक और सिक्का!', 'Undiyalla innoru rooba vizhundhuchu!', 'Gullak mein ek aur sikka!'],
    ['One stop. Minimum fare.', 'அடுத்த ஸ்டாப்தான், மினிமம் சார்ஜ்!', 'अगला स्टॉप, मिनिमम किराया!', 'Adutha stop thaan, minimum charge!', 'Agla stop, minimum kiraaya!'],
    ['The scoreboard gets pocket money.', 'ஸ்கோர் போர்டுக்கு பாக்கெட் மணி!', 'स्कोरबोर्ड की पॉकेट मनी आ गई!', 'Score boardukku pocket money!', 'Scoreboard ki pocket money aa gayi!'],
    ['One run on the instalment plan.', 'பவுண்டரியை ஈ.எம்.ஐ.ல வாங்குறாங்க!', 'चौका किश्तों में आ रहा है!', 'Boundary EMI la vaanguraanga!', 'Chauka kishton mein aa raha hai!'],
    ['Tiny deposit. Big savings plan.', 'சிறு துளி பெரு வெள்ளம், பாஸ்!', 'बूँद बूँद से स्कोर बनेगा!', 'Siru thuli peru vellam, boss!', 'Boond boond se score banega!'],
    ['No bulk orders today.', 'மொத்தமா இல்ல, சில்லறையா தர்றாங்க!', 'थोक नहीं, खुदरा चल रहा है!', 'Mothamaa illa, sillareyaa tharraanga!', 'Thok nahin, khudra chal raha hai!'],
    ['One run. Keep the change.', 'ஒண்ணு போதும், மீதி நீங்களே வச்சுக்கோங்க!', 'एक रख लो, बाकी टिप है!', 'Onnu podhum, meedhi vechukkonga!', 'Ek rakh lo, baaki tip hai!'],
    ['That run came in a sample pack.', 'இது சாம்பிள்தான், மெயின் பிக்சர் இனிமேதான்!', 'ये तो ट्रेलर है, पिक्चर बाकी है!', 'Idhu sample thaan, padam inime thaan!', 'Yeh toh trailer hai, picture baaki hai!'],
    ['The meter finally says something.', 'மீட்டர் ஓடுது சார், ஏறுங்க!', 'मीटर चालू है, बैठ जाओ!', 'Meter odudhu sir, yerunga!', 'Meter chaalu hai, baith jaao!'],
    ['A tiny taste of the biryani.', 'ஒரு பருக்கைதான், பிரியாணியே இல்ல!', 'बिरयानी में बस एक दाना मिला!', 'Oru parukkai thaan, biryani illa!', 'Biryani mein bas ek daana mila!'],
    ['Add to cart, keep shopping.', 'கார்ட்ல போட்டாச்சு, இன்னும் வாங்கலாம்!', 'कार्ट में डालो, आगे बढ़ो!', 'Cart la pottaachu, innum vaangalaam!', 'Cart mein daalo, aage badho!']
  ],
  '2': [
    ['Return ticket. Very economical.', 'போன இடத்துக்கே ரிட்டர்ன் டிக்கெட்!', 'रिटर्न टिकट भी ले लिया!', 'Pona edathukke return ticket!', 'Return ticket bhi le liya!'],
    ['Buy one, get one free!', 'ஒண்ணு வாங்கினா ஒண்ணு ஃப்ரீ!', 'एक के साथ एक मुफ़्त!', 'Onnu vaanginaa onnu free!', 'Ek ke saath ek muft!'],
    ['There and back. Forgot the keys?', 'வீட்டைப் பூட்டினோமான்னு திரும்பி வந்தாச்சு!', 'गैस बंद की थी? वापस चलो!', 'Veetta poottinomaa? Thirumbi vaanga!', 'Gas band ki thi? Vaapas chalo!'],
    ['Double strong, like filter coffee.', 'டபுள் ஸ்ட்ராங் ஃபில்டர் காபி!', 'चाय भी आज डबल कड़क!', 'Double strong filter coffee!', 'Chai bhi aaj double kadak!'],
    ['Free cardio with every double.', 'ஜிம் ஃபீஸ் மிச்சம், தலைவா!', 'जिम की फ़ीस बच गई!', 'Gym fees micham, thalaivaa!', 'Gym ki fees bach gayi!'],
    ['Two scoops, same price!', 'ஒரே காசுக்கு ரெண்டு ஸ்கூப்பு!', 'एक दाम में दो स्कूप!', 'Ore kaasukku rendu scoop!', 'Ek daam mein do scoop!']
  ],
  '3': [
    ['Somebody call an auto for the next trip!', 'அடுத்த ட்ரிப்புக்கு ஆட்டோ கூப்பிடுங்கப்பா!', 'अगली बार ऑटो बुला लेना!', 'Adutha tripukku auto koopidunga!', 'Agli baar auto bula lena!'],
    ['That’s a whole workout in whites.', 'இது கிரிக்கெட்டா, மாரத்தானா?', 'क्रिकेट है या मैराथन?', 'Idhu cricket aa, marathon aa?', 'Cricket hai ya marathon?'],
    ['The fitness watch wants a timeout.', 'வாட்சுக்கே மூச்சு வாங்குது பாஸ்!', 'घड़ी भी हाँफने लगी!', 'Watchukke moochu vaangudhu boss!', 'Ghadi bhi haanfne lagi!'],
    ['Three trips. Where’s the petrol allowance?', 'மூணு ட்ரிப்பு, பெட்ரோல் காசு யாரு தருவா?', 'तीन चक्कर, पेट्रोल कौन देगा?', 'Moonu trip, petrol kaasu yaaru tharuvaa?', 'Teen chakkar, petrol kaun dega?']
  ],
  '4': [
    ['Four runs, zero delivery charges!', 'டோர் டெலிவரி, சார்ஜ் கிடையாது!', 'होम डिलीवरी, चार्ज ज़ीरो!', 'Door delivery, charge kedaiyaadhu!', 'Home delivery, charge zero!'],
    ['The rope just got a missed call.', 'பவுண்டரி லைனுக்கு ஒரு மிஸ்டு கால்!', 'रस्सी पर मिस्ड कॉल आ गई!', 'Boundary line ukku oru missed call!', 'Rassi par missed call aa gayi!'],
    ['Express service. No local stops.', 'இது எக்ஸ்பிரஸ், நடுவுல நிக்காது!', 'एक्सप्रेस है, बीच में नहीं रुकेगी!', 'Idhu express, naduvula nikkaadhu!', 'Express hai, beech mein nahin rukegi!'],
    ['The ball’s got weekend plans.', 'பந்துக்கு வீக்கெண்ட் பிளான் போல!', 'गेंद तो घूमने निकल पड़ी!', 'Pandhukku weekend plan pola!', 'Gend toh ghoomne nikal padi!'],
    ['That boundary needs a toll booth.', 'அங்க ஒரு டோல் கேட் வைங்கப்பா!', 'वहाँ टोल नाका लगाओ यार!', 'Anga oru toll gate vainga paa!', 'Wahaan toll naaka lagaao yaar!'],
    ['That’s a family pack of singles.', 'சிங்கிளோட ஃபேமிலி பேக் இது!', 'सिंगल का फ़ैमिली पैक!', 'Single oda family pack idhu!', 'Single ka family pack!'],
    ['The boundary just got a visitor.', 'வாசல்ல யாரு? பந்து வந்திருக்கு!', 'दरवाज़े पे कौन? गेंद है जी!', 'Vaasalla yaaru? Pandhu vandhirukku!', 'Darwaaze pe kaun? Gend hai ji!']
  ],
  '6': [
    ['Cabin crew, prepare for landing!', 'பந்து பறக்குது, சீட் பெல்ட் போடுங்க!', 'कुर्सी की पेटी बाँध लीजिए!', 'Pandhu parakkudhu, seat belt podunga!', 'Kursi ki peti baandh leejiye!'],
    ['Does that ball have a passport?', 'பந்துக்கு பாஸ்போர்ட் இருக்காப்பா?', 'गेंद का पासपोर्ट बना है ना?', 'Pandhukku passport irukkaa paa?', 'Gend ka passport bana hai na?'],
    ['That ball just switched to flight mode.', 'பந்து ஃப்ளைட் மோடுக்கு போயிடுச்சு!', 'गेंद फ़्लाइट मोड में चली गई!', 'Pandhu flight mode ku poyiduchu!', 'Gend flight mode mein chali gayi!'],
    ['Even the moon wants a helmet!', 'நிலாவுக்கும் ஒரு ஹெல்மெட் குடுங்க!', 'चाँद को भी हेलमेट दो!', 'Nilaavukkum oru helmet kudunga!', 'Chaand ko bhi helmet do!'],
    ['Send the pin. We’ll collect it.', 'லொகேஷன் அனுப்பு, வந்து எடுத்துக்கறோம்!', 'लोकेशन भेजो, लेने आते हैं!', 'Location anuppu, vandhu eduthukkrom!', 'Location bhejo, lene aate hain!'],
    ['Air traffic control, that one’s ours!', 'ஏர்போர்ட்டுக்கு சொல்லுங்க, அது நம்ம பந்து!', 'एयरपोर्ट वालों, वो हमारी गेंद है!', 'Airport ku sollunga, adhu namma pandhu!', 'Airport waalon, woh hamaari gend hai!'],
    ['The ball owes us roaming charges.', 'ரோமிங் சார்ஜ் யாரு கட்டுறது?', 'रोमिंग का बिल कौन भरेगा?', 'Roaming charge yaaru katturadhu?', 'Roaming ka bill kaun bharega?']
  ],
  W: [
    ['The group chat just changed captains.', 'நம்ம குரூப்புல கேப்டனையே மாத்திட்டாங்க!', 'ग्रुप में कप्तान बदल गया!', 'Namma group la captain ah maathittaanga!', 'Group mein kaptaan badal gaya!'],
    ['Tea break for the batter!', 'டீ சூடா இருக்கு, வாங்க பாஸ்!', 'चाय गरम है, आ जाइए!', 'Tea soodaa irukku, vaanga boss!', 'Chai garam hai, aa jaaiye!'],
    ['The pavilion says welcome back!', 'பெவிலியன்ல வழக்கமான சீட்டு காலியா?', 'पवेलियन में वही पुरानी सीट खाली है?', 'Pavilion la vazhakkamaana seat kaaliyaa?', 'Pavilion mein puraani seat khaali hai?'],
    ['And that tab has been closed.', 'அந்த டேபை க்ளோஸ் பண்ணிட்டாரு!', 'ये वाला टैब बंद हो गया!', 'Andha tab ah close pannittaaru!', 'Yeh waala tab band ho gaya!'],
    ['Someone save that reaction as a sticker.', 'இந்த ரியாக்ஷனை ஸ்டிக்கர் ஆக்குங்கப்பா!', 'इसका स्टिकर बनाओ यार!', 'Indha reaction ah sticker aakkunga!', 'Iska sticker banaao yaar!'],
    ['The interval arrived without a warning!', 'சொல்லாம கொள்ளாம இன்டர்வல் விட்டுட்டாங்க!', 'बिना बताए इंटरवल आ गया!', 'Sollaama kollaama interval vittuttaanga!', 'Bina bataaye interval aa gaya!']
  ],
  Wd: [
    ['One free run. No coupon needed.', 'கூப்பன் இல்லாமலே ஒரு ரன் ஃப்ரீ!', 'बिना कूपन एक रन मुफ़्त!', 'Coupon illaamale oru run free!', 'Bina coupon ek run muft!'],
    ['That ball took the wrong exit.', 'பந்து ரூட் மாறிப் போச்சு சார்!', 'गेंद ग़लत मोड़ ले गई!', 'Pandhu route maari pochu sir!', 'Gend galat mod le gayi!'],
    ['A gift, and we get the ball again!', 'ரன்னும் கொடுத்து பந்தும் திருப்பித் தர்றாங்க!', 'रन भी मिला, गेंद भी बची!', 'Runn um kuduthu ball um thiruppi tharaanga!', 'Run bhi mila, gend bhi bachi!'],
    ['The GPS is recalculating.', 'மேப்ஸ் போட்டும் வழி தப்பிடுச்சே!', 'मैप बोला, रास्ता बदल रहा हूँ!', 'Maps pottum vazhi thappiduche!', 'Map bola, raasta badal raha hoon!'],
    ['Wrong address. Correct scoreboard.', 'அட்ரஸ் தப்பு, கணக்கு கரெக்ட்டு!', 'पता ग़लत, हिसाब सही!', 'Address thappu, kanakku correct!', 'Pata galat, hisaab sahi!']
  ]
}

// Count each outcome in innings order, before display filters are applied.
export function indexCalls({feed, latest}) {
  const index = new Map()
  let previous, streak, counts
  for (const b of feed) {
    if (previous?.innings !== b.innings) {
      counts = {}
      previous = null
    }
    const r = b.result
    streak = r === previous?.result ? streak + 1 : 1
    const n = counts[r] ?? 0
    counts[r] = n + 1
    index.set(b.seq, {
      previous:previous?.result, streak, n:n + latest.game * 3 + b.innings,
      target:b.innings === 2 ? latest.target : null
    })
    previous = b
  }
  return index
}

function special(b, {previous, streak}, target) {
  if (target && b.runs >= target)
    return [
      'Chase complete! Cue the victory dance!',
      `${b.team === 'Chennai' ? 'சென்னை' : 'மும்பை'} அணி வெற்றி! விசில் அடிங்க!`,
      `${b.team === 'Chennai' ? 'चेन्नई' : 'मुंबई'} जीती! सीटी बजाओ!`,
      'Jeyichaachu! Melam vaasinga!',
      'Jeet gaye! Dhol bajaao!'
    ]
  if (target && (b.legal === 120 || b.wickets === 10)) {
    return target === b.runs + 1
      ? ['A tie! Who wrote this script?', 'டை ஆச்சு! யாருப்பா கதாசிரியர்?', 'टाई! किसने लिखी ये स्क्रिप्ट?', 'Tie aachu! Yaaruppa script writer?', 'Tie! Kisne likhi yeh script?']
      : [
        `${b.team === 'Chennai' ? 'Mumbai' : 'Chennai'} win! Whistles out!`,
        `${b.team === 'Chennai' ? 'மும்பை' : 'சென்னை'} வெற்றி! விசில் அடிங்க!`,
        `${b.team === 'Chennai' ? 'मुंबई' : 'चेन्नई'} जीती! सीटी बजाओ!`,
        `${b.team === 'Chennai' ? 'Mumbai' : 'Chennai'} jeyichaachu! Whistle adinga!`,
        `${b.team === 'Chennai' ? 'Mumbai' : 'Chennai'} jeeti! Seeti bajaao!`
      ]
  }
  if (b.result === 'W' && streak === 2)
    return ['Two in a row! Is this a queue?', 'வரிசையா போறீங்க, ரேஷன் கடையா?', 'दो लगातार! लाइन लगी है क्या?', 'Varisaiyaa poreenga, ration kadaiyaa?', 'Do lagataar! Line lagi hai kya?']
  if (b.result === '0' && streak === 3)
    return ['Three dots. Who’s typing?', 'மூணு புள்ளி! யாருப்பா டைப் பண்றது?', 'तीन डॉट! कौन टाइप कर रहा है?', 'Moonu pulli! Yaaru type panradhu?', 'Teen dot! Kaun type kar raha hai?']
  if (b.result === '1' && streak === 3)
    return ['Third single running. Start a singles club!', 'மூணாவது சிங்கிள்! சங்கம் ஆரம்பிக்கலாமா?', 'तीसरा सिंगल! क्लब खोल लें?', 'Moonaavadhu single! Sangam aarambikkalaamaa?', 'Teesra single! Club khol lein?']
  if (b.result === '6' && streak === 2)
    return ['Back-to-back sixes! Frequent flyer miles!', 'மறுபடியும் சிக்ஸா? சீசன் டிக்கெட்டா?', 'फिर छक्का! सीज़न पास है क्या?', 'Marubadiyum six aa? Season ticket aa?', 'Phir chhakka! Season pass hai kya?']
  if (b.result === '4' && streak === 2)
    return ['Another four! Is the replay button stuck?', 'இன்னொரு பவுண்டரி! ரீப்ளேனு நினைச்சேனே!', 'फिर चौका! मुझे लगा रीप्ले है!', 'Innoru boundary! Replay nu nenachene!', 'Phir chauka! Mujhe laga replay hai!']
  if (b.result === '0' && previous === '6')
    return ['From flight mode to silent mode.', 'ஃப்ளைட் மோட்ல இருந்து சைலன்ட் மோடுக்கு!', 'फ़्लाइट मोड से साइलेंट मोड!', 'Flight mode la irundhu silent mode ukku!', 'Flight mode se silent mode!']
  if (target && b.legal === 119 && b.result !== 'Wd')
    return ['One ball left. Who hid the remote?', 'கடைசி பந்து பாக்கி! கரண்ட் போகாதே!', 'एक गेंद बाकी! बिजली मत जाना!', 'Kadaisi pandhu baaki! Current pogaadhe!', 'Ek gend baaki! Bijli mat jaana!']
}

function classic(b, lang, batter, bowler, target) {
  if (lang === 'en') return b.commentary
  const ta = lang === 'ta'
  if (ta) {
    const result = {
      W: `${bowler} வீசிய பந்தில் ${batter} ஆட்டமிழந்தார்.`,
      Wd: `${bowler} வீசியது வைடு. ஒரு கூடுதல் ரன்.`,
      0: `${batter} ரன் எடுக்கவில்லை.`,
      1: `${batter} ஒரு ரன் எடுத்தார்.`,
      2: `${batter} இரண்டு ரன்கள் எடுத்தார்.`,
      3: `${batter} மூன்று ரன்கள் எடுத்தார்.`,
      4: `பவுண்டரி! ${batter} அடித்த பந்து எல்லைக்கோட்டைத் தொட்டது.`,
      6: `சிக்சர்! ${batter} பந்தை எல்லைக்கோட்டுக்கு வெளியே அனுப்பினார்.`
    }[b.result]
    const need = target - b.runs
    if (target && need > 0 && b.legal < 120 && b.wickets < 10) {
      const runs = need === 1 ? 'ஒரு ரன்' : `${need} ரன்கள்`
      const balls = 120 - b.legal
      const remaining = balls === 1 ? 'ஒரு பந்து' : `${balls} பந்துகள்`
      return `${result} இலக்கை எட்ட இன்னும் ${runs} தேவை. ${remaining} மீதம்.`
    }
    return `${result} ஸ்கோர் ${b.runs}/${b.wickets}.`
  }
  const result = {
    W: bowler + ' की गेंद पर ' + batter + ' आउट।',
    Wd: 'वाइड से एक अतिरिक्त रन।',
    0: 'इस गेंद पर कोई रन नहीं।',
    1: batter + ' ने एक रन लिया।',
    2: batter + ' ने दो रन लिए।',
    3: batter + ' ने तीन रन लिए।',
    4: batter + ' ने चौका लगाया!',
    6: batter + ' ने छक्का लगाया!'
  }[b.result]
  const need = target - b.runs
  if (target && need > 0 && b.legal < 120 && b.wickets < 10) {
    return result + ' अब ' + (120 - b.legal) + ' गेंदों में ' + need + ' रन चाहिए।'
  }
  return result + ' स्कोर ' + b.runs + '/' + b.wickets + '।'
}

export function describe(b, lang, comedy, ctx = {}) {
  const i = {en:0, ta:1, hi:2}[lang]
  const local = name => names[name]?.[i - 1] || name
  const batter = local(b.batter), bowler = local(b.bowler)
  const matchup = [bowler + ' to ' + batter, bowler + ' பந்தில் ' + batter, batter + ' को ' + bowler + ' की गेंद'][i]
  const target = b.target ?? ctx.target
  const bank = jokes[b.result]
  const call = calls[b.result]
  const line = special(b, ctx, target) || bank[(ctx.n ?? b.seq) % bank.length]
  const text = comedy ? line[i] : classic(b, lang, batter, bowler, target)
  const wide = b.result === 'Wd'
  const speaker = wide ? bowler : batter
  const heading = b.result === 'W' ? [batter + ' out!', batter + ' அவுட்!', batter + ' आउट!'][i]
    : speaker + ' · ' + call[i]
  const speech = (k, name) => comedy ? call[k] + (call[k].endsWith('!') ? ' ' : ', ') + line[k] : text
  const phonetic = lang === 'hi'
    ? comedy ? call[4] + (call[4].endsWith('!') ? ' ' : ', ') + line[4]
      : (wide ? b.bowler : b.batter) + ', ' + call[4]
    : null
  return {
    matchup, result:call[i], text, lang, heading:comedy ? heading : '',
    spoken:speech(i, speaker), phonetic,
  }
}
