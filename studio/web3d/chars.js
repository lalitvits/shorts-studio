/* The 3D characters (old man, young man in a yellow hoodie, young woman in a sari, Riya, Chintu),
   built exactly like their preview pages, posed per video frame and rendered to a transparent PNG.
   Python calls R3.render({...}) through a headless browser (see studio/three_d.py). */
(function(){
  var renderer, scene, camera, stool, CH = {};
  var TARGET_Y = 0.9, PHI = 1.42, STEP_H = 0.46, stepStool = null;

  function init(){
    var canvas = document.getElementById('view');
    renderer = new THREE.WebGLRenderer({canvas:canvas, antialias:true, alpha:true, preserveDrawingBuffer:true});
    renderer.setPixelRatio(1);
    renderer.setClearColor(0x000000, 0);
    renderer.outputEncoding = THREE.sRGBEncoding;
    renderer.shadowMap.enabled = true;
    renderer.shadowMap.type = THREE.PCFSoftShadowMap;
    scene = new THREE.Scene();
    camera = new THREE.OrthographicCamera(-1, 1, 1, -1, 0.1, 50);
    scene.add(new THREE.HemisphereLight(0xffffff, col(0x8fa3c4), 0.85));
    var sun = new THREE.DirectionalLight(0xfff4e0, 0.95);
    sun.position.set(2.2, 4, 3); sun.castShadow = true;
    sun.shadow.mapSize.set(2048, 2048);
    sun.shadow.camera.left = -1.8; sun.shadow.camera.right = 1.8;
    sun.shadow.camera.top = 2.4; sun.shadow.camera.bottom = -0.6;
    sun.shadow.camera.near = 0.5; sun.shadow.camera.far = 12;
    sun.shadow.bias = -0.0015;
    scene.add(sun);
    var rim = new THREE.DirectionalLight(0xbcd4ff, 0.45);
    rim.position.set(-3, 2, -3); scene.add(rim);
    var ground = new THREE.Mesh(new THREE.CircleGeometry(1.5, 48), new THREE.ShadowMaterial({opacity:0.22}));
    ground.rotation.x = -Math.PI/2; ground.receiveShadow = true; scene.add(ground);
    stool = mesh(new THREE.CylinderGeometry(0.2, 0.22, 0.38, 28), mat(0xB9855A, 0.8));
    stool.position.set(0, 0.19, -0.03); stool.receiveShadow = true; stool.visible = false; scene.add(stool);
    stepStool = new THREE.Group();                    /* a wooden step stool someone stands on (top at STEP_H) */
    var wd = mat(0x9a6a40, 0.6), wd2 = mat(0x7a5030, 0.6);
    var stTop = new THREE.Mesh(new THREE.BoxGeometry(0.5, 0.05, 0.38), wd); stTop.position.y = STEP_H - 0.025;
    stTop.castShadow = stTop.receiveShadow = true; stepStool.add(stTop);
    [[-1,-1],[-1,1],[1,-1],[1,1]].forEach(function(q){
      var lg = new THREE.Mesh(new THREE.BoxGeometry(0.045, STEP_H - 0.05, 0.045), wd2);
      lg.position.set(q[0]*0.21, (STEP_H - 0.05)/2, q[1]*0.15); lg.rotation.z = -q[0]*0.05; lg.castShadow = true; stepStool.add(lg); });
    [-1, 1].forEach(function(s){ var rr = new THREE.Mesh(new THREE.BoxGeometry(0.44, 0.035, 0.03), wd2);
      rr.position.set(0, 0.16, s*0.15); stepStool.add(rr); });
    stepStool.visible = false; scene.add(stepStool);
  }

  /* ---------------------------------------------------------------- helpers */
  /* Colours are written as sRGB hex; three.js r128 works in linear light, so convert them (otherwise they look washed out). */
  function col(c){ return new THREE.Color(c).convertSRGBToLinear(); }
  function mat(c, r){ return new THREE.MeshStandardMaterial({color:col(c), roughness:r == null ? 0.75 : r, metalness:0}); }
  /* squared-off shoulders on a round (lathe) torso: widen it sideways around the shoulder line, sloping down from the neck */
  function shoulderize(g, yc, w, amt){
    var p = g.attributes.position;
    for(var i = 0; i < p.count; i++){
      var y = p.getY(i), d = (y - yc)/w, k = y > yc ? Math.exp(-d*d*1.6) : Math.exp(-d*d);
      p.setX(i, p.getX(i)*(1 + amt*k));
    }
    p.needsUpdate = true; g.computeVertexNormals(); return g;
  }
  function mesh(geo, m){ var x = new THREE.Mesh(geo, m); x.castShadow = true; return x; }
  function sphere(r, m){ return mesh(new THREE.SphereGeometry(r, 28, 20), m); }
  function capsule(r, len, m){
    var g = new THREE.Group();
    var c = mesh(new THREE.CylinderGeometry(r, r, len, 22), m); c.position.y = -len/2;
    var a = sphere(r, m), b = sphere(r, m); b.position.y = -len;
    g.add(c, a, b); return g;
  }
  function hairTexture(M){
    var hc = document.createElement('canvas'); hc.width = hc.height = 256;
    var hx = hc.getContext('2d'); if(!hx) return;
    hx.fillStyle = '#c8c8c8'; hx.fillRect(0, 0, 256, 256);
    var seed = 7; function rnd(){ seed = (seed * 16807) % 2147483647; return seed / 2147483647; }
    for(var i = 0; i < 900; i++){
      var g = 140 + Math.floor(rnd()*115), x0 = rnd()*256;
      hx.strokeStyle = 'rgb('+g+','+g+','+g+')'; hx.lineWidth = 1 + rnd()*2;
      hx.beginPath(); hx.moveTo(x0, rnd()*256); hx.lineTo(x0 + rnd()*10 - 5, rnd()*256); hx.stroke();
    }
    var ht = new THREE.CanvasTexture(hc);
    ht.wrapS = ht.wrapT = THREE.RepeatWrapping; ht.repeat.set(3, 1); ht.encoding = THREE.sRGBEncoding;
    M.hair.map = ht; M.hair.bumpMap = ht; M.hair.bumpScale = 0.006;
  }

  /* ---------------------------------------------------------------- characters */
  var MATS = {
    oldman: function(){ return {
      skin:mat(0xD9A882,0.7), skinDark:mat(0xC4916C,0.75), hair:mat(0xDCDCE2,0.6), line:mat(0xB07F5C,0.8),
      hoodie:mat(0x7A8F6A,0.9), hoodieDark:mat(0x5F7353,0.9), jeans:mat(0x6B5847,0.9),
      shoe:mat(0x4A3B30,0.6), sole:mat(0x2E2520,0.7), white:mat(0xFFFFFF,0.35),
      iris:mat(0x5A3A22,0.4), pupil:mat(0x17110F,0.3), lip:mat(0xB5645A,0.6), mouth:mat(0x4A1A1E,0.8)}; },
    hoodie: function(){ return {
      skin:mat(0xE3B08A,0.65), skinDark:mat(0xD09A74,0.7), hair:mat(0x5A4030,0.5),
      hoodie:mat(0xF7C24A,0.85), hoodieDark:mat(0xE5A52C,0.85), jeans:mat(0x3B5FA8,0.9),
      shoe:mat(0xF6F6F6,0.6), sole:mat(0xE2574C,0.7), white:mat(0xFFFFFF,0.35),
      iris:mat(0x5A3A22,0.4), pupil:mat(0x17110F,0.3), lip:mat(0xB5645A,0.6), mouth:mat(0x4A1A1E,0.8)}; },
    rahul: function(){ var R = MATS.hoodie();        /* Rahul: Aman's build in a blue hoodie, black hair, glasses */
      R.skin = mat(0xC98E66, 0.65); R.skinDark = mat(0xB47B55, 0.7); R.hair = mat(0x15100D, 0.5);
      R.hoodie = mat(0x3D7FD9, 0.85); R.hoodieDark = mat(0x2C63B3, 0.85); R.jeans = mat(0x55585F, 0.9);
      R.sole = mat(0x2C63B3, 0.7); R.lip = mat(0x9E5A4C, 0.6); R.glasses = true; return R; },
    police: function(){ var P = MATS.hoodie();      /* a constable: khaki uniform, black hair, a thick moustache, beret */
      P.skin = mat(0xB98058, 0.65); P.skinDark = mat(0xA36D48, 0.7); P.hair = mat(0x141010, 0.5);
      P.hoodie = mat(0xC2A46A, 0.85); P.hoodieDark = mat(0xA88A52, 0.85); P.jeans = mat(0xB89A60, 0.9);
      P.shoe = mat(0x1A1614, 0.4); P.sole = mat(0x0E0C0B, 0.6); P.lip = mat(0x8E4E40, 0.6); P.police = true; return P; },
    neha: function(){ var N = MATS.woman();         /* Neha: a pink kurta with a white dupatta, long open hair */
      N.sari = mat(0xF6F2EC, 0.75); N.sariHex = 0xEE8FB0; N.blouseHex = 0xEE8FB0; N.blouse = mat(0xEE8FB0, 0.75);
      N.jeans = mat(0xEE8FB0, 0.9); N.hair = mat(0x2A1A14, 0.5); N.shoe = mat(0xC9A27A, 0.5); return N; },
    aunty: function(){ var A = MATS.woman(); A.sari = mat(0xE0457B, 0.7); A.jeans = mat(0xC23A6C, 0.9);
      A.hair = mat(0x241612, 0.55); A.sariHex = 0xE0457B; A.blouseHex = 0x2E8B57; A.blouse = mat(0x2E8B57, 0.75); return A; },
    dadi: function(){ var D = MATS.woman();         /* Dadi: 70s, a cream sari with a maroon border, grey hair in a bun, glasses */
      D.skin = mat(0xD9A47E, 0.75); D.skinDark = mat(0xC48F6A, 0.8); D.hair = mat(0xC9C9CF, 0.6);
      D.sari = mat(0xF1E6CF, 0.8); D.sariHex = 0xF1E6CF; D.blouseHex = 0x8E2B3A; D.blouse = mat(0x8E2B3A, 0.8); D.jeans = mat(0xE8DCC2, 0.9);
      D.shoe = mat(0x6B4B33, 0.6); D.bun = true; D.glasses = true; D.wrinkles = true; D.stoop = true; return D; },
    teacher: function(){ var T = MATS.woman();      /* Teacher: a teal sari, glasses, hair in a neat bun */
      T.sari = mat(0x1E8C8A, 0.7); T.sariHex = 0x1E8C8A; T.blouseHex = 0xE9B44C; T.blouse = mat(0xE9B44C, 0.75); T.jeans = mat(0x177271, 0.9);
      T.hair = mat(0x241713, 0.5); T.bun = true; T.glasses = true; return T; },
    schoolkid: function(){ var K = MATS.hoodie();   /* a schoolboy: white shirt with a collar, red tie, navy trousers, black shoes */
      K.hoodie = mat(0xF4F4F0, 0.8); K.hoodieDark = mat(0xD8D8D2, 0.8); K.jeans = mat(0x22305A, 0.85); K.hair = mat(0x18110D, 0.5);
      K.shoe = mat(0x15120F, 0.4); K.sole = mat(0x0B0A09, 0.6); K.collar = true; K.tie = 0xC0282D; K.noHood = true; return K; },
    shopkeeper: function(){ var S = MATS.hoodie();  /* the shopkeeper: a cream kurta, brown trousers, moustache, pot belly */
      S.skin = mat(0xC78E66, 0.7); S.skinDark = mat(0xB27A55, 0.75); S.hair = mat(0x1C1512, 0.5);
      S.hoodie = mat(0xEFE4CC, 0.85); S.hoodieDark = mat(0xD8C9A8, 0.85); S.jeans = mat(0x6B5240, 0.9);
      S.shoe = mat(0x5A3E2A, 0.6); S.sole = mat(0x2E2018, 0.7); S.moustache = true; S.belly = true; S.kurta = true; S.noHood = true; return S; },
    doctor: function(){ var Dr = MATS.hoodie();     /* the doctor: a white coat over a blue shirt, stethoscope, glasses */
      Dr.skin = mat(0xD6A47E, 0.65); Dr.hair = mat(0x1E1714, 0.5);
      Dr.hoodie = mat(0xFAFAFA, 0.6); Dr.hoodieDark = mat(0xDADDE2, 0.7); Dr.jeans = mat(0x3A3F4A, 0.85);
      Dr.shoe = mat(0x221C18, 0.4); Dr.sole = mat(0x111, 0.6); Dr.glasses = true; Dr.coat = 0x7DA9D8; Dr.stetho = true; Dr.noHood = true; return Dr; },
    crooner: function(){ var Cr = MATS.hoodie();    /* a retro crooner: black tuxedo, white shirt front, black bow tie, big swept hair */
      Cr.skin = mat(0xC98F66, 0.65); Cr.skinDark = mat(0xB47A54, 0.7); Cr.hair = mat(0x141010, 0.45);
      Cr.hoodie = mat(0x14151B, 0.55); Cr.hoodieDark = mat(0x0A0A0E, 0.5); Cr.jeans = mat(0x14151B, 0.6);
      Cr.shoe = mat(0x0C0C0E, 0.25); Cr.sole = mat(0x050505, 0.6); Cr.coat = 0xF6F6F2; Cr.coatW = 0.12; Cr.bowtie = true; Cr.noHood = true; return Cr; },
    kalu: function(){ var K = MATS.hoodie();        /* Kalu: tall, dark-skinned, a plain black T-shirt, blue jeans, dark sneakers, a short crop */
      K.skin = mat(0x8E5A3A, 0.6); K.skinDark = mat(0x7A4B2F, 0.65); K.hair = mat(0x0F0B09, 0.55);
      K.hoodie = mat(0x17181C, 0.9); K.hoodieDark = mat(0x0E0F12, 0.9); K.jeans = mat(0x4A6E9E, 0.9);
      K.shoe = mat(0x2C2D31, 0.5); K.sole = mat(0xE9E6DF, 0.7); K.lip = mat(0x7A4236, 0.6); K.noHood = true; K.tee = true; return K; },
    father: function(){ var F = MATS.hoodie();      /* the strict father: a light-blue formal shirt, dark trousers, moustache, stern brows */
      F.skin = mat(0xC4895F, 0.7); F.skinDark = mat(0xAE7550, 0.75); F.hair = mat(0x1A1513, 0.5);
      F.hoodie = mat(0xAFCBE8, 0.75); F.hoodieDark = mat(0x8EAED0, 0.75); F.jeans = mat(0x34363C, 0.85);
      F.shoe = mat(0x1A1410, 0.35); F.sole = mat(0x0D0B09, 0.6); F.moustache = true; F.collar = true; F.stern = true; F.noHood = true; return F; },
    woman: function(){ return {
      skin:mat(0xE8B890,0.6), skinDark:mat(0xD6A27A,0.7), hair:mat(0x4A3020,0.5), gold:mat(0xE8B84A,0.4),
      lash:mat(0x1E1614,0.5), lips:mat(0xD0566E,0.45),
      hoodie:mat(0xffffff,0.75), hoodieDark:mat(0x16807A,0.8), blouse:mat(0x1F7A5C,0.75), sari:mat(0xC62845,0.7),
      jeans:mat(0xB02040,0.9), shoe:mat(0xE8B84A,0.45), sole:mat(0x8A6A1F,0.7), white:mat(0xFFFFFF,0.35),
      iris:mat(0x6B4226,0.35), pupil:mat(0x17110F,0.3), lip:mat(0x8E2F45,0.6), mouth:mat(0x4A1A1E,0.8)}; },
    /* Chintu: 20, a charcoal crew-neck T-shirt, navy jeans with a brown belt, white sneakers with teal heel tabs,
       black hair with a tufted fringe, light stubble, warm tan skin */
    chintu: function(){ return {
      skin:mat(0xC98D66,0.5), skinDark:mat(0xB57A55,0.6), hair:mat(0x1C120C,0.5), stubble:new THREE.MeshStandardMaterial({color:col(0x2a1c14), roughness:1, transparent:true, opacity:0.22, depthWrite:false}),
      hoodie:mat(0x262A31,0.92), hoodieDark:mat(0x1B1E23,0.9), jeans:mat(0x1E2C48,0.85), belt:mat(0x4A2E1C,0.45), buckle:mat(0xB8B8B8,0.2),
      shoe:mat(0xF7F7F4,0.45), sole:mat(0xD8CFBF,0.7), accent:mat(0x1F8A7D,0.5), white:mat(0xFFFFFF,0.3),
      iris:mat(0x7A4318,0.3), pupil:mat(0x140904,0.25), lip:mat(0xB86A5C,0.45), mouth:mat(0x4A1018,0.8)}; },
    /* Riya: 22, a red satin dress, long wavy dark-brown hair, gold hoops, necklace and bracelet, red heels */
    riya: function(){ var m = {
      skin:mat(0xEFBD99,0.5), skinDark:mat(0xDDA584,0.6), hair:mat(0x2A160E,0.45), gold:mat(0xD9A441,0.25),
      lash:mat(0x140C0A,0.5), lips:mat(0xD04A62,0.3),
      hoodie:mat(0xffffff,0.38), hoodieDark:mat(0x7D0B20,0.45), blouse:mat(0x9C1029,0.38), sari:mat(0x9C1029,0.38),
      jeans:mat(0xEFBD99,0.5), shoe:mat(0x7D0B20,0.25), sole:mat(0x5A0716,0.4), white:mat(0xFFFFFF,0.3),
      iris:mat(0x5E3417,0.3), pupil:mat(0x120804,0.25), lip:mat(0xB33A52,0.4), mouth:mat(0x4A1018,0.8)};
      m.gold.metalness = 0.9; return m; }
  };

  var NECK = 0.07, NECK_W = 0.03;   /* women: a shorter neck */
                                   /* a visible neck: the head sits this much above the shoulders */
  var V2 = {hoodie:1, rahul:1, police:1, oldman:1, woman:1, riya:1, aunty:1, neha:1, chintu:1, dadi:1, teacher:1, schoolkid:1, shopkeeper:1, doctor:1, father:1, crooner:1, kalu:1};   /* improved face and motion */
  var BODY2 = {hoodie:1, rahul:1, police:1, oldman:1, schoolkid:1, shopkeeper:1, doctor:1, father:1, crooner:1, kalu:1};   /* shaped torso and arms */
  var HAIR_LEN = {kalu:0.62, crooner:1.22, father:0.9, shopkeeper:0.88, doctor:0.93, schoolkid:1.05}, HAIR_SWEEP = {kalu:0, crooner:0.55, father:0.6, shopkeeper:-0.7, doctor:0.35, schoolkid:-0.1};
  var HAIR2 = {hoodie:1, rahul:1, schoolkid:1, shopkeeper:1, doctor:1, father:1, crooner:1, kalu:1};                       /* hair in tapered locks */
  var BANDC = [0.47, 0.3, 1.0, 1.1, 0.0, 0.1];   /* Chintu's bandage: centre y, height, top r, bottom r, z, tilt */
  var BANDAGE_Y = 0.66, BANDAGE_R = [0.8, 0.86, 0.0], BANDAGE_TILT = 0.12;
  function build(kind){
    var outfit = null;                               /* "hoodie@3c78d8": the same character in another outfit colour */
    var bandage = kind.indexOf('+bandage') > 0; kind = kind.replace('+bandage', '');   /* "chintu+bandage": injured, a cloth bandage round the head */
    if(kind.indexOf('@') > 0){ outfit = parseInt(kind.split('@')[1], 16); kind = kind.split('@')[0]; }
    var cctvOn = kind === 'aunty_cctv'; if(cctvOn) kind = 'aunty';   /* the CCTV-aunty gag: a camera on her head */
    var M = MATS[kind](), v2 = !!V2[kind], body2 = !!BODY2[kind], hair2 = !!HAIR2[kind], kind0 = kind; M.lip.side = THREE.DoubleSide;
    if(outfit != null){
      var oc = new THREE.Color(outfit).convertSRGBToLinear(), od = oc.clone().multiplyScalar(0.8);
      if(!M.sari){ M.hoodie.color.copy(oc); M.hoodieDark.color.copy(od); }           /* the top */
      else { M.sari.color.copy(oc); M.sariHex = outfit; if(M.jeans) M.jeans.color.copy(od); }   /* the sari (the blouse stays) */
    }
    if(kind === 'rahul' || kind === 'police' || kind === 'schoolkid' || kind === 'shopkeeper' || kind === 'doctor' || kind === 'father' || kind === 'crooner' || kind === 'kalu') kind = 'hoodie';
    if(kind === 'neha' || kind === 'dadi' || kind === 'teacher') kind = 'woman';             /* same body and face rig as Aman, his own colours */
    if(kind !== 'oldman') hairTexture(M);
    var rig = {kind:kind, v2:v2, J:{}, eyes:[], brows:[], headBias:0, spineBias:0, browBias:0, SK:null};
    var J = rig.J;
    var root = new THREE.Group(); root.position.y = 0.80; root.rotation.order = 'YXZ'; scene.add(root); rig.root = root;
    var riya = kind === 'riya', aunty = kind === 'aunty', woman = kind === 'woman' || riya || aunty, chintu = kind === 'chintu';
    var FAT = aunty ? 1.42 : 1;                       /* the aunty: a broad, heavy build */

    var pelvis = sphere(0.17, M.jeans);
    pelvis.scale.set(woman ? 0.95 : chintu ? 0.9 : 1.12, 0.7, woman ? 0.75 : chintu ? 0.72 : 0.85); pelvis.position.y = 0.02; root.add(pelvis);
    var spine = new THREE.Group(); root.add(spine); J.spine = spine;
    function torso2(depth){                            /* a shaped torso: broad chest and shoulders, narrower waist, ribbed hem */
      var tp2 = [[0.001,-0.08],[0.168,-0.075],[0.172,0.0],[0.162,0.1],[0.163,0.2],[0.178,0.31],[0.18,0.39],[0.165,0.45],[0.12,0.5],[0.07,0.525],[0.001,0.53]]
        .map(function(q){ return new THREE.Vector2(q[0], q[1]); });
      var t2 = mesh(shoulderize(new THREE.LatheGeometry(new THREE.SplineCurve(tp2).getPoints(40), 40), 0.41, 0.075, 0.3), M.hoodie);
      t2.scale.set(1.2, 1, depth); spine.add(t2); rig.chest = t2; rig.chestZ = depth;
      var hm = mesh(new THREE.TorusGeometry(0.152, 0.016, 8, 40), M.hoodieDark); hm.rotation.x = Math.PI/2; hm.scale.set(1.36, 0.98*depth/0.88, 1); hm.position.y = -0.06; spine.add(hm);
      return t2;
    }

    /* torso */
    if(kind === 'oldman'){
      if(body2) torso2(0.95); else { var chest = capsule(0.17, 0.30, M.hoodie); chest.position.y = 0.42; chest.scale.set(1.2, 1, 0.96); spine.add(chest); }
      var pocket = mesh(new THREE.BoxGeometry(0.2, 0.085, 0.03), M.hoodieDark); pocket.position.set(0, 0.13, 0.152); spine.add(pocket);
      var hood = mesh(new THREE.TorusGeometry(0.085, 0.04, 14, 28), M.hoodieDark);
      hood.rotation.x = Math.PI/2 - 0.25; hood.position.set(0, 0.485, -0.015); hood.scale.set(1.15, 1.1, 1); spine.add(hood);
      [0,1,2].forEach(function(i){ var d = sphere(0.013, M.hoodieDark); d.scale.z = 0.5; d.position.set(0, 0.37 - 0.075*i, 0.166); spine.add(d); });
      var neck = mesh(new THREE.CylinderGeometry(0.05, 0.06, 0.3, 18), M.skinDark); neck.visible = false; neck.position.y = 0.6; spine.add(neck);
      var crewO = mesh(new THREE.TorusGeometry(0.088, 0.016, 8, 28), M.hoodieDark); crewO.rotation.x = Math.PI/2 - 0.18; crewO.position.set(0, 0.47, 0.01); spine.add(crewO);
      rig.headBias = -0.07; rig.spineBias = 0.12;
    } else if(kind === 'hoodie' || chintu){
      if(!chintu && !body2){ var chest2 = capsule(0.17, 0.30, M.hoodie); chest2.position.y = 0.42; chest2.scale.set(1.2, 1, 0.85); spine.add(chest2); }
      if(body2){
        torso2(0.88);
        if(M.collar){                                  /* a shirt collar and buttons down the front */
          [-1,1].forEach(function(s){ var cl = mesh(new THREE.BoxGeometry(0.075, 0.012, 0.05), M.hoodieDark); cl.position.set(0.04*s, 0.505, 0.07); cl.rotation.set(0.5, 0.45*s, -0.5*s); spine.add(cl); });
          [0,1,2,3].forEach(function(i){ var bt = sphere(0.007, M.hoodieDark); bt.scale.z = 0.5; bt.position.set(0, 0.42 - 0.1*i, 0.155 - (i === 0 ? 0.002 : 0)); spine.add(bt); });
        }
        if(M.tie){ var tieM = mat(M.tie, 0.5);
          var knot = mesh(new THREE.BoxGeometry(0.03, 0.025, 0.02), tieM); knot.position.set(0, 0.47, 0.135); spine.add(knot);
          var tieB = mesh(new THREE.CylinderGeometry(0.022, 0.012, 0.2, 4), tieM); tieB.rotation.y = Math.PI/4; tieB.scale.z = 0.35; tieB.position.set(0, 0.35, 0.158); spine.add(tieB); }
        if(M.kurta){                                   /* the kurta: a short placket with buttons, longer hem */
          var plk = mesh(new THREE.BoxGeometry(0.03, 0.15, 0.006), M.hoodieDark); plk.position.set(0, 0.42, 0.156); spine.add(plk);
          var kh = mesh(new THREE.CylinderGeometry(0.21, 0.23, 0.14, 32, 1, true), M.hoodie); kh.material = M.hoodie; kh.scale.z = 0.85; kh.position.y = -0.12; spine.add(kh); }
        if(M.belly){ var bel = sphere(0.17, M.hoodie); bel.scale.set(1.12, 1.15, 0.86); bel.position.set(0, 0.15, 0.035); spine.add(bel); }
        if(M.coat){                                    /* an open white coat: the shirt showing down the middle, lapels, pockets */
          var shirt = mesh(new THREE.BoxGeometry(M.coatW || 0.07, 0.36, 0.01), mat(M.coat, 0.7)); shirt.position.set(0, 0.32, 0.158); spine.add(shirt);
          [-1,1].forEach(function(s){
            var lap = mesh(new THREE.BoxGeometry(0.035, 0.17, 0.008), M.hoodieDark); lap.position.set(0.05*s, 0.42, 0.157); lap.rotation.z = 0.25*s; spine.add(lap);
            var pk = mesh(new THREE.BoxGeometry(0.07, 0.06, 0.008), M.hoodieDark); pk.position.set(0.1*s, 0.08, 0.142); spine.add(pk);
          });
          var cl2 = mesh(new THREE.CylinderGeometry(0.2, 0.22, 0.14, 32, 1, true), M.hoodie); cl2.scale.z = 0.86; cl2.position.y = -0.12; spine.add(cl2); }
        if(M.bowtie){                                  /* a black bow tie at the collar */
          var btM = mat(0x050507, 0.4), bk = sphere(0.016, btM); bk.position.set(0, 0.475, 0.16); spine.add(bk);
          [-1,1].forEach(function(s){ var w = mesh(new THREE.ConeGeometry(0.03, 0.06, 4), btM);
            w.rotation.z = s*Math.PI/2; w.scale.z = 0.4; w.position.set(0.032*s, 0.475, 0.158); spine.add(w); }); }
        if(M.stetho){                                  /* a stethoscope round the neck */
          var stM = mat(0x2A2D33, 0.35), ring = mesh(new THREE.TorusGeometry(0.085, 0.007, 8, 32, Math.PI*1.4), stM);
          ring.rotation.x = Math.PI/2 - 0.35; ring.rotation.z = -Math.PI*0.2 + Math.PI; ring.position.set(0, 0.475, 0.02); spine.add(ring);
          [-1,1].forEach(function(s){ var tb = mesh(new THREE.CylinderGeometry(0.006, 0.006, 0.17, 6), stM); tb.position.set(0.055*s, 0.38, 0.158); tb.rotation.z = 0.1*s; spine.add(tb); });
          var chp = mesh(new THREE.CylinderGeometry(0.02, 0.02, 0.01, 16), mat(0xC9CED6, 0.25)); chp.rotation.x = Math.PI/2; chp.position.set(0.065, 0.29, 0.165); spine.add(chp); }
        if(!M.police && !M.noHood) [-1,1].forEach(function(s){      /* hoodie drawstrings with metal tips */
          var st = mesh(new THREE.CylinderGeometry(0.005, 0.005, 0.15, 6), M.white); st.position.set(0.035*s, 0.4, 0.148); st.rotation.x = -0.12; spine.add(st);
          var tip = mesh(new THREE.CylinderGeometry(0.007, 0.007, 0.022, 8), mat(0xC9CED6, 0.3)); tip.position.set(0.035*s, 0.318, 0.158); spine.add(tip);
        });
      }
      if(chintu){                                      /* from his design: a lathe-shaped crew-neck T-shirt, jeans, belt and buckle (design units x 0.28) */
        var bd = new THREE.Group(); bd.scale.setScalar(0.28); spine.add(bd);
        var tprof = new THREE.SplineCurve([[0,-.12],[.49,-.1],[.5,.25],[.53,.65],[.61,1.08],[.66,1.38],[.62,1.62],[.48,1.8],[.28,1.9],[0,1.93]]
          .map(function(q){ return new THREE.Vector2(q[0], q[1]); })).getPoints(48);
        var tor = mesh(shoulderize(new THREE.LatheGeometry(tprof, 48), 1.5, 0.25, 0.42), M.hoodie); tor.scale.set(1, 1, 0.68); bd.add(tor);
        var pc = mesh(new THREE.CylinderGeometry(0.56, 0.55, 0.42, 40), M.jeans); pc.position.y = -0.1; pc.scale.set(1, 1, 0.78); bd.add(pc);
        var belt = mesh(new THREE.CylinderGeometry(0.575, 0.575, 0.09, 40), M.belt); belt.position.y = 0.1; belt.scale.set(1, 1, 0.79); bd.add(belt);
        var buckle = mesh(new THREE.BoxGeometry(0.12, 0.09, 0.03), M.buckle); buckle.position.set(0, 0.1, 0.45); bd.add(buckle);
        var crew = mesh(new THREE.TorusGeometry(0.27, 0.035, 10, 32), M.hoodieDark); crew.position.y = 1.86; crew.rotation.x = Math.PI/2 - 0.12; bd.add(crew);
        var neckC = mesh(new THREE.CylinderGeometry(0.24, 0.3, 0.9, 28), M.skin); neckC.visible = false; neckC.position.y = 2.2; bd.add(neckC);
        M.buckle.metalness = 1;
      } else {
        if(!M.police && !M.noHood){
        var pocket2 = mesh(new THREE.BoxGeometry(0.2, 0.085, 0.03), M.hoodieDark); pocket2.position.set(0, 0.13, 0.135); spine.add(pocket2);
        if(!body2) [-1,1].forEach(function(s){ var d = sphere(0.012, M.white); d.position.set(0.03*s, 0.37, 0.148); spine.add(d); });
        } else {
          var neckP = mesh(new THREE.CylinderGeometry(0.05, 0.06, 0.3, 18), M.skinDark); neckP.visible = false; neckP.position.y = 0.6; spine.add(neckP);
          var collar = mesh(new THREE.TorusGeometry(0.088, 0.02, 8, 24), M.hoodieDark); collar.rotation.x = Math.PI/2 - 0.2; collar.position.y = 0.475; spine.add(collar);
          if(!M.tee) [0,1,2].forEach(function(i){ var bt = sphere(0.009, mat(0xD9B44A, 0.3)); bt.position.set(0, 0.4 - 0.08*i, 0.16); spine.add(bt); });   /* a T-shirt: just the crew neck */
        }
      }
      if(M.police){                                    /* uniform: belt with buckle, two chest pockets, shoulder flaps */
        var beltP = mesh(new THREE.TorusGeometry(0.17, 0.022, 8, 32), mat(0x2A1E14, 0.5)); beltP.rotation.x = Math.PI/2;
        beltP.scale.set(1.22, 0.88, 1); beltP.position.y = 0.06; spine.add(beltP);
        var bk = mesh(new THREE.BoxGeometry(0.05, 0.035, 0.01), mat(0xD9B44A, 0.3)); bk.position.set(0, 0.06, 0.155); spine.add(bk);
        [-1,1].forEach(function(s){
          var pk = mesh(new THREE.BoxGeometry(0.075, 0.07, 0.01), M.hoodieDark); pk.position.set(0.075*s, 0.42, 0.145); spine.add(pk);
        });
      }
      if(!chintu && !M.police && !M.noHood){
        var hood2 = mesh(new THREE.TorusGeometry(0.085, 0.04, 14, 28), M.hoodieDark);
        hood2.rotation.x = Math.PI/2 - 0.25; hood2.position.set(0, 0.485, -0.015); hood2.scale.set(1.15, 1.1, 1); spine.add(hood2);
        var crewH = mesh(new THREE.TorusGeometry(0.088, 0.016, 8, 28), M.hoodieDark); crewH.rotation.x = Math.PI/2 - 0.18; crewH.position.set(0, 0.47, 0.01); spine.add(crewH);
        var neck2 = mesh(new THREE.CylinderGeometry(0.05, 0.06, 0.3, 18), M.skinDark); neck2.visible = false; neck2.position.y = 0.6; spine.add(neck2);
      }
    } else {
      var prof = [[0.15,-0.09],[0.168,-0.02],[0.152,0.06],[0.118,0.16],[0.134,0.25],[0.15,0.33],[0.14,0.39],[0.09,0.44],[0.05,0.465]]
        .map(function(p){ return new THREE.Vector2(p[0], p[1]); });
      M.hoodie.side = THREE.DoubleSide;
      var chestG = shoulderize(new THREE.LatheGeometry(prof, 36), 0.39, 0.07, riya ? 0.12 : 0.5);
      (function(){
        var p = chestG.attributes.position, c = new Float32Array(p.count*3),
            a = col(riya ? 0x9C1029 : M.blouseHex || 0x1F7A5C), b = col(riya ? 0x9C1029 : M.sariHex || 0xC62845);
        for(var v = 0; v < p.count; v++){ var k = p.getY(v) > 0.2 ? a : b; c[v*3] = k.r; c[v*3+1] = k.g; c[v*3+2] = k.b; }
        chestG.setAttribute('color', new THREE.BufferAttribute(c, 3));
      })();
      M.hoodie.vertexColors = true;
      var chest3 = mesh(chestG, M.hoodie); chest3.scale.set(1.15*FAT, 1, 0.8*FAT); spine.add(chest3);
      if(aunty){                                      /* a round belly under the sari */
        var belly = sphere(0.16, M.sari); belly.scale.set(1.35, 0.95, 0.92); belly.position.set(0, 0.11, 0.025); spine.add(belly);
      }
      if(riya){                                       /* bare shoulders and collarbones, a thin gold chain */
        var shoulders = mesh(new THREE.SphereGeometry(1, 32, 20, 0, Math.PI*2, 0, Math.PI*0.42), M.skin);
        shoulders.scale.set(v2 ? 0.225 : 0.19, 0.12, 0.125); shoulders.position.y = 0.355; spine.add(shoulders);
        var chain = mesh(new THREE.TorusGeometry(0.07, 0.0035, 6, 40), M.gold);
        chain.rotation.x = Math.PI/2 - 0.55; chain.position.set(0, 0.425, 0.03); spine.add(chain);
        var pend = sphere(0.009, M.gold); pend.position.set(0, 0.385, 0.088); spine.add(pend);
        var neckR = mesh(new THREE.CylinderGeometry(0.041, 0.048, 0.16, 18), M.skin); neckR.visible = false; neckR.position.y = 0.55; spine.add(neckR);
        rig.browBias = 0.08;
      }
      var drape = new THREE.Group(); drape.position.set(0, 0.27, 0); drape.rotation.z = 0.75; if(!riya) spine.add(drape);
      var pallu = mesh(new THREE.TorusGeometry(0.175, 0.018, 10, 48), M.sari);
      pallu.rotation.x = Math.PI/2; pallu.scale.set(1.2, 0.82, 4.5); drape.add(pallu);
      if(v2 && !riya){                                 /* soft pleats running along the pallu */
        var foldM = M.sari.clone(); foldM.color.multiplyScalar(0.8);
        [-0.045, 0, 0.045].forEach(function(dz){
          var fd = mesh(new THREE.TorusGeometry(0.183, 0.0035, 6, 48, Math.PI*0.9), foldM); fd.castShadow = false;
          fd.rotation.x = Math.PI/2; fd.rotation.z = Math.PI*0.05; fd.scale.set(1.2, 0.82, 1); fd.position.y = dz; drape.add(fd);
        });
      }
      if(!riya){
      var tail = mesh(new THREE.BoxGeometry(0.15, 0.42, 0.014), M.sari); tail.position.set(0.13, 0.2, -0.15); tail.rotation.z = -0.06; spine.add(tail);
      var tailEdge = mesh(new THREE.BoxGeometry(0.152, 0.035, 0.016), M.gold); tailEdge.position.set(0.142, -0.005, -0.15); tailEdge.rotation.z = -0.06; spine.add(tailEdge);
      var trim = mesh(new THREE.TorusGeometry(0.052, 0.008, 8, 28), M.gold); trim.rotation.x = Math.PI/2; trim.scale.set(1.15, 0.8, 1); trim.position.y = 0.465; spine.add(trim);
      var neck3 = mesh(new THREE.CylinderGeometry(0.041, 0.048, 0.16, 18), M.skin); neck3.visible = false; neck3.position.y = 0.55; spine.add(neck3);
      }
      rig.browBias = 0.08;
    }

    /* head */
    var RX = woman ? 0.15 : 0.156, RY = woman ? 0.185 : 0.19, RZ = 0.17;
    function faceZ(x, y){ return RZ*Math.sqrt(Math.max(0, 1 - (x*x)/(RX*RX) - (y*y)/(RY*RY))); }
    var head = new THREE.Group(); head.position.y = (chintu ? 0.735 : 0.69) + (woman ? NECK_W : NECK) + (kind === 'hoodie' || kind === 'oldman' ? 0.025 : 0); spine.add(head); J.head = head;
    if(kind0 === 'schoolkid') head.scale.setScalar(1.14);   /* a child: a bigger head for the body */
    (function(){                                      /* the neck: a shaped column that moves with the head (wider than a tube,
                                                         flatter front to back, set behind the chin, flaring into the shoulders) */
      var R = woman ? 0.06 : 0.074, base = woman ? 0.44 : chintu ? 0.5 : 0.455, hy = head.position.y, bot = base - hy;
      var pr = [[R*0.82, -0.02], [R*0.92, -0.08], [R*0.9, -0.13], [R*0.93, bot*0.55], [R*0.98, bot + 0.07], [R*0.95, bot + 0.03], [R*0.85, bot]]   /* no flare: it stays inside the collar */;
      pr.sort(function(a, b){ return a[1] - b[1]; });
      var g = new THREE.LatheGeometry(pr.map(function(q){ return new THREE.Vector2(q[0], q[1]); }), 32);
      var nm = M.skin.clone(); nm.color.multiplyScalar(0.86); var nk = mesh(g, nm);   /* a touch darker: the shade under the jaw */ nk.scale.z = 0.86; nk.position.set(0, hy, -0.022); spine.add(nk); rig.neck = nk;   /* on the body at the head's pivot: its base stays in the collar when the head turns */
      if(kind0 === 'schoolkid'){ nk.scale.multiplyScalar(1.14); nk.scale.z = 0.86*1.14; }
    })();
    var skull = sphere(1, M.skin); skull.scale.set(RX, RY, RZ); head.add(skull);
    function hairLock(hM, c, a, ph, th1, sweep, rad, hang, out){   /* one tapered lock over the head (then hanging down) */
      var pts = [], n = 8;
      for(var u = 0; u <= n; u++){
        var th = 0.04 + (th1 - 0.04)*u/n, f = ph + sweep*u/n, lift = 1 + 0.035*Math.sin(Math.PI*u/n);
        pts.push(new THREE.Vector3(c[0] + a[0]*lift*Math.sin(th)*Math.sin(f), c[1] + a[1]*lift*Math.cos(th), c[2] + a[2]*lift*Math.sin(th)*Math.cos(f)));
      }
      if(hang > 0){ var e = pts[pts.length - 1], o = out || 0;
        for(var h = 1; h <= 4; h++) pts.push(new THREE.Vector3(e.x*(1 + o*h/4), e.y - hang*h/4, e.z + (e.z < 0 ? -0.01 : 0.005)*h)); }
      var path = new THREE.CatmullRomCurve3(pts), tub = hang > 0 ? 34 : 24, rs = 7, g = new THREE.TubeGeometry(path, tub, rad, rs, false);
      var pa = g.attributes.position;
      for(var i2 = 0; i2 <= tub; i2++){
        var cc = path.getPointAt(i2/tub), q = i2/tub, tp = q < 0.15 ? 0.5 + q*3.3 : 1 - 0.85*Math.pow((q - 0.15)/0.85, 1.6);
        for(var b = 0; b <= rs; b++){
          var v = i2*(rs + 1) + b;
          pa.setXYZ(v, cc.x + (pa.getX(v) - cc.x)*tp, cc.y + (pa.getY(v) - cc.y)*tp*0.7, cc.z + (pa.getZ(v) - cc.z)*tp);
        }
      }
      g.computeVertexNormals();
      var lm = mesh(g, hM); head.add(lm); return lm;
    }
    var jaw = sphere(woman ? 0.1 : 0.11, M.skin); jaw.position.set(0, woman ? -0.085 : -0.088, 0.02); jaw.scale.set(woman ? 1 : 1.05, 1, 1.05); head.add(jaw);

    if(kind === 'oldman'){
      var capO = mesh(new THREE.SphereGeometry(1, 36, 18, 0, Math.PI*2, 0, Math.PI*0.3), M.hair);
      capO.scale.set(RX*1.07, RY*1.07, RZ*1.1); capO.rotation.x = -0.95; head.add(capO);
      var backO = sphere(0.15, M.hair); backO.position.set(0, -0.01, -0.045); backO.scale.set(1.06, 1.1, 1.05); head.add(backO);
    } else if(kind === 'hoodie'){
      var capH = mesh(new THREE.SphereGeometry(1, 40, 28), M.hair);
      capH.scale.set(RX*1.12, RY*0.95, RZ*1.05); capH.position.set(0, 0.055, -0.035); head.add(capH);
      var fr = mesh(new THREE.SphereGeometry(1, 32, 20), M.hair);
      fr.scale.set(0.11, 0.045, 0.05); fr.position.set(0.02, 0.135, 0.085); fr.rotation.z = -0.2; head.add(fr);
      var backH = sphere(0.15, M.hair); backH.position.set(0, -0.01, -0.045); backH.scale.set(1.06, 1.1, 1.05); head.add(backH);
      if(hair2){                                       /* hair in tapered locks: crown to ends, a swept fringe, a soft shine */
        fr.visible = false;
        var hM = M.hair.clone(); hM.map = null; hM.bumpMap = null; hM.roughness = 0.42; hM.metalness = 0.04; hM.color.multiplyScalar(0.62);
        var hs = 11 + kind0.length*977; function hr(){ hs = (hs*16807) % 2147483647; return hs/2147483647; }
        var cx0 = 0, cy0 = 0.055, cz0 = -0.035, ax = RX*1.12*1.05, ay = RY*0.95*1.06, az = RZ*1.05*1.05;
        for(var q = 0; q < 34; q++){
          var ph = -Math.PI + (q + 0.5)*2*Math.PI/34 + (hr() - 0.5)*0.12, fwd = Math.cos(ph);
          var th1 = fwd > 0.55 ? 1.12 + hr()*0.08 : fwd > -0.2 ? 1.5 + hr()*0.1 : 2.2 + hr()*0.1;
          hairLock(hM, [cx0, cy0, cz0], [ax, ay, az], ph, th1*(HAIR_LEN[kind0] || 1), fwd > 0.55 ? (HAIR_SWEEP[kind0] || -0.35) : 0.05*(hr() - 0.5), 0.017 + hr()*0.006, 0);
        }
        for(var q2 = 0; q2 < 5; q2++) hairLock(hM, [cx0, cy0, cz0], [ax, ay, az], 0.15 + q2*0.12, 1.2*(HAIR_LEN[kind0] || 1), (HAIR_SWEEP[kind0] || -0.35)*1.6, 0.02, 0);   /* the fringe, swept to one side */
      }
    } else if(chintu){
    } else {
      var capW = mesh(new THREE.SphereGeometry(1, 40, 28), M.hair);
      capW.scale.set(RX*1.13, RY*0.97, RZ*1.06); capW.position.set(0, 0.055, -0.035); head.add(capW);
      var backW = sphere(0.15, M.hair); backW.position.set(0, -0.01, -0.045); backW.scale.set(1.06, 1.1, 1.05); head.add(backW);
      var fall = mesh(new THREE.SphereGeometry(1, 32, 24), M.hair);
      fall.scale.set(RX*1.08, 0.27, 0.085); fall.position.set(0, -0.15, -0.115); head.add(fall);
      if(riya){                                        /* long wavy hair: waves down the back and over the shoulders */
        fall.scale.set(RX*1.25, 0.42, 0.1); fall.position.set(0, -0.3, -0.11);
        [-1,1].forEach(function(s){
          for(var k = 0; k < 6; k++){
            var w = sphere(0.045, M.hair); w.scale.set(0.9, 1.35, 0.8);
            w.position.set((0.15 + 0.012*Math.sin(k*1.9))*s + 0.018*Math.sin(k*2.3)*s, -0.1 - k*0.075, 0.02 - 0.008*k);
            w.visible = !v2; head.add(w);
          }
          for(var j = 0; j < 4; j++){
            var b2 = sphere(0.06, M.hair); b2.scale.set(1, 1.4, 0.8);
            b2.position.set((0.05 + 0.045*j)*s, -0.36 - 0.03*Math.sin(j*2), -0.1); b2.visible = !v2; head.add(b2);
          }
          var hoop = mesh(new THREE.TorusGeometry(0.022, 0.0035, 8, 24), M.gold);
          hoop.position.set(0.15*s, -0.055, 0.01); hoop.rotation.y = 1.3*s; head.add(hoop);
        });
      }
      [-1,1].forEach(function(s){
        var lock = mesh(new THREE.SphereGeometry(1, 24, 20), M.hair);
        lock.scale.set(0.036, 0.17, 0.045); lock.position.set(0.152*s, -0.12, 0.015); lock.rotation.z = 0.05*s; lock.visible = !aunty && !M.bun; head.add(lock);
      });
      if(M.bun){ fall.visible = false; var bunT = sphere(0.075, M.hair); bunT.scale.set(1.1, 0.9, 0.9); bunT.position.set(0, 0.06, -0.18); head.add(bunT); }
      if(aunty){                                       /* hair pulled back into a bun; a big red bindi */
        fall.visible = false;
        var bun = sphere(0.085, M.hair); bun.scale.set(1.1, 0.9, 0.9); bun.position.set(0, 0.11, -0.17); head.add(bun);
        var bindi = sphere(0.014, mat(0xC0141E, 0.4)); bindi.scale.z = 0.35; bindi.position.set(0, 0.075, faceZ(0, 0.075) + 0.002); head.add(bindi);
        if(cctvOn){
        /* a CCTV camera mounted on top of her head, scanning the street */
        var camM = mat(0xEDEFF2, 0.35), camD = mat(0x2A2D33, 0.4);
        var base = mesh(new THREE.CylinderGeometry(0.035, 0.045, 0.02, 20), camD); base.position.y = 0.19; head.add(base);
        var pole = mesh(new THREE.CylinderGeometry(0.015, 0.015, 0.08, 12), camD); pole.position.y = 0.23; head.add(pole);
        var pan = new THREE.Group(); pan.position.y = 0.27; pan.scale.setScalar(1.6); head.add(pan); rig.cctv = pan;
        var tilt = new THREE.Group(); tilt.rotation.x = 0.25; pan.add(tilt);
        var body = mesh(new THREE.BoxGeometry(0.075, 0.07, 0.2), camM); body.position.z = 0.04; tilt.add(body);
        var hood = mesh(new THREE.BoxGeometry(0.09, 0.012, 0.23), camM); hood.position.set(0, 0.041, 0.05); tilt.add(hood);
        var lensR = mesh(new THREE.CylinderGeometry(0.03, 0.03, 0.012, 20), camD); lensR.rotation.x = Math.PI/2; lensR.position.z = 0.142; tilt.add(lensR);
        var glass = mesh(new THREE.CylinderGeometry(0.021, 0.021, 0.006, 20), mat(0x101418, 0.05)); glass.rotation.x = Math.PI/2; glass.position.z = 0.149; tilt.add(glass);
        var led = new THREE.Mesh(new THREE.SphereGeometry(0.007, 10, 8), new THREE.MeshBasicMaterial({color:col(0xff2020)}));
        led.position.set(0.026, -0.022, 0.141); tilt.add(led); rig.cctvLed = led;
        }
      }
      var frW = mesh(new THREE.SphereGeometry(1, 32, 20), M.hair);
      frW.scale.set(0.115, 0.045, 0.05); frW.position.set(-0.02, 0.132, 0.082); frW.rotation.z = 0.22; head.add(frW);
      if(v2 && !aunty && !M.bun){                      /* long hair in tapered locks: a centre parting, locks framing the face, falling down the back */
        frW.visible = false;
        var hW = M.hair.clone(); hW.map = null; hW.bumpMap = null; hW.roughness = 0.4; hW.metalness = 0.04; hW.color.multiplyScalar(0.6);
        var ws = 5; function wr(){ ws = (ws*16807) % 2147483647; return ws/2147483647; }
        var wc = [0, 0.055, -0.035], wa = [RX*1.13*1.05, RY*0.97*1.06, RZ*1.06*1.05], long = riya ? 0.42 : 0.3;
        for(var qw = 0; qw < 44; qw++){
          var phw = -Math.PI + (qw + 0.5)*2*Math.PI/44, fw = Math.cos(phw), sd = phw < 0 ? -1 : 1;
          if(fw > 0.75) hairLock(hW, wc, wa, phw, 1.05 + wr()*0.08, sd*0.55, 0.018 + wr()*0.005, 0);           /* swept from the parting */
          else if(fw > 0.1) hairLock(hW, wc, wa, phw, 1.5 + wr()*0.1, sd*0.12, 0.019 + wr()*0.006, long*0.75, 0.06);   /* framing the face */
          else hairLock(hW, wc, wa, phw, 1.95 + wr()*0.1, 0.03*(wr() - 0.5), 0.021 + wr()*0.006, long, 0.05);       /* down the back */
        }
      }
    }

    /* eyes, brows, ears */
    [-1,1].forEach(function(s){
      var earM = M.skin.clone(); earM.color.lerp(col(0xE0707A), 0.16);
      var ear = sphere(woman ? 0.026 : 0.03, v2 ? earM : M.skinDark); ear.scale.set(0.5, 1, 0.7); ear.position.set(RX*s, -0.005, 0); head.add(ear);
      var ex = (woman ? 0.06 : 0.058)*s, ey = woman ? 0.016 : 0.02, ez = faceZ(ex, ey);
      var eye = new THREE.Group(); eye.position.set(ex, ey, ez - (woman ? 0.006 : 0.005));
      var w, ir, pu, gl;
      if(woman){
        eye.rotation.y = 0.3*s;
        w = mesh(new THREE.SphereGeometry(0.03, 24, 16), M.white); w.scale.set(1.25, 0.95, 0.4);
        ir = mesh(new THREE.SphereGeometry(0.018, 20, 14), M.iris); ir.scale.z = 0.4; ir.position.z = 0.0075;
        pu = mesh(new THREE.SphereGeometry(0.009, 16, 12), M.pupil); pu.scale.z = 0.4; pu.position.z = 0.012;
        gl = mesh(new THREE.SphereGeometry(0.0045, 10, 8), M.white); gl.position.set(0.007, 0.008, 0.016);
        var lash = new THREE.Mesh(new THREE.TorusGeometry(0.037, 0.0045, 6, 22, Math.PI), M.lash);
        lash.scale.y = 0.72; lash.position.set(0, 0.002, 0.006);
        var wing = mesh(new THREE.BoxGeometry(0.016, 0.005, 0.004), M.lash); wing.castShadow = false;
        wing.position.set(0.042*s, 0.008, 0.002); wing.rotation.z = 0.5*s;
        eye.add(lash, wing);
      } else {
        w = mesh(new THREE.SphereGeometry(0.028, 24, 16), M.white); w.scale.set(1.2, 0.75, 0.4);
        ir = mesh(new THREE.SphereGeometry(0.0135, 20, 14), M.iris); ir.scale.z = 0.4; ir.position.z = 0.0085;
        pu = mesh(new THREE.SphereGeometry(0.0065, 16, 12), M.pupil); pu.scale.z = 0.4; pu.position.z = 0.0125;
        gl = mesh(new THREE.SphereGeometry(0.003, 10, 8), M.white); gl.position.set(0.005, 0.005, 0.015);
      }
      [w, ir, pu, gl].forEach(function(x){ x.castShadow = false; });
      eye.add(w, ir, pu, gl); head.add(eye); rig.eyes.push(eye);
      if(v2){                                          /* a real upper eyelid that blinks and droops with the mood */
        var wr0 = w.geometry.parameters.radius, lg = new THREE.Group(); lg.scale.set(wr0*w.scale.x*1.1, wr0*w.scale.y*1.14, wr0*w.scale.z*1.4); eye.add(lg);
        var lidM = M.skin.clone(); lidM.color.multiplyScalar(woman ? 1 : 0.93);
        var lid = mesh(new THREE.SphereGeometry(1, 28, 14, 0, Math.PI*2, 0, Math.PI/2), lidM); lid.castShadow = false; lg.add(lid);
        var lashV = mesh(new THREE.TorusGeometry(1.0, 0.07, 6, 28, Math.PI), M.hair); lashV.castShadow = false; lashV.rotation.y = Math.PI; lashV.rotation.x = Math.PI/2; lid.add(lashV);
        (rig.lids = rig.lids || []).push(lid);
        (rig.irises = rig.irises || []).push([ir, pu, gl].map(function(m){ return {m:m, x:m.position.x, y:m.position.y}; }));
      }

      var by = woman ? 0.072 : 0.064, brow;
      if(kind === 'oldman') brow = mesh(new THREE.BoxGeometry(0.062, 0.017, 0.015), M.hair);
      else if(woman) brow = mesh(new THREE.BoxGeometry(0.056, 0.007, 0.008), M.hair);
      else brow = mesh(new THREE.BoxGeometry(0.058, 0.011, 0.012), M.hair);
      brow.position.set(ex, by, faceZ(ex, by) + (woman ? 0.002 : 0.004));
      if(woman) brow.rotation.y = 0.3*s;
      brow.userData = {side:s, y:by}; brow.castShadow = false; head.add(brow); rig.brows.push(brow);
    });

    if(M.police || M.moustache) [-1,1].forEach(function(s){   /* a thick black moustache */
        var mu = sphere(0.022, M.hair); mu.castShadow = false; mu.scale.set(1.7, 0.6, 0.6); mu.rotation.z = -0.3*s;
        mu.position.set(0.026*s, -0.066, faceZ(0.026*s, -0.066) + 0.009); head.add(mu);
      });
    if(M.stern) rig.browBias = 0.16;
    if(M.police){                                     /* a navy beret with a badge */
      var beret = sphere(0.17, mat(0x1E2840, 0.7)); beret.scale.set(1.05, 0.38, 1.05); beret.position.set(0.02, 0.15, -0.01); beret.rotation.z = -0.15; head.add(beret);
      var band = mesh(new THREE.TorusGeometry(0.152, 0.012, 8, 32), mat(0x141A2C, 0.7)); band.rotation.x = Math.PI/2; band.position.set(0, 0.125, -0.01); head.add(band);
      var badge = mesh(new THREE.CylinderGeometry(0.02, 0.02, 0.006, 16), mat(0xD9B44A, 0.3)); badge.rotation.x = Math.PI/2 - 0.3;
      badge.position.set(-0.06, 0.15, faceZ(-0.06, 0.12) + 0.03); head.add(badge);
      rig.browBias = 0.22;                             /* stern */
    }
    if(M.glasses){                                    /* round black-framed glasses */
      var gm = mat(0x111114, 0.3);
      [-1,1].forEach(function(s){
        var ex = 0.058*s, ey = 0.02, rim = mesh(new THREE.TorusGeometry(0.036, 0.0055, 8, 28), gm);
        rim.position.set(ex, ey, faceZ(ex, ey) + 0.012); rim.rotation.y = 0.28*s; head.add(rim);
        var arm_ = mesh(new THREE.BoxGeometry(0.006, 0.006, 0.12), gm); arm_.position.set(0.135*s, ey + 0.005, 0.05); head.add(arm_);
      });
      var brg = mesh(new THREE.CylinderGeometry(0.004, 0.004, 0.03, 8), gm); brg.rotation.z = Math.PI/2;
      brg.position.set(0, 0.03, faceZ(0, 0.03) + 0.014); head.add(brg);
    }
    /* nose, mustache, wrinkles, mouth */
    if(kind === 'oldman'){
      var nose = sphere(0.026, M.skinDark); nose.scale.set(0.8, 1.25, 1); nose.position.set(0, -0.03, faceZ(0, -0.03) + 0.006); head.add(nose);
      [-1,1].forEach(function(s){
        var mu = sphere(0.02, M.hair); mu.castShadow = false;
        mu.scale.set(1.6, 0.6, 0.6); mu.rotation.z = -0.3*s;
        mu.position.set(0.024*s, -0.068, faceZ(0.024*s, -0.068) + 0.008); head.add(mu);
      });
      [0.1, 0.122].forEach(function(y){
        var wr = mesh(new THREE.BoxGeometry(0.055, 0.004, 0.006), M.line); wr.castShadow = false;
        wr.position.set(0, y, faceZ(0, y) - 0.001); head.add(wr);
      });
    } else if(woman){
      var noseW = sphere(0.016, M.skin); noseW.scale.set(0.8, 1.1, 0.9); noseW.position.set(0, -0.035, faceZ(0, -0.035) + 0.004); head.add(noseW);
      if(M.wrinkles){                                  /* forehead lines and laugh lines */
        var lnM = mat(0xA9785A, 0.8);
        [0.105, 0.125].forEach(function(y){ var wr = mesh(new THREE.BoxGeometry(0.05, 0.003, 0.004), lnM); wr.castShadow = false; wr.position.set(0, y, faceZ(0, y) - 0.0008); head.add(wr); });
        [-1,1].forEach(function(s){ var ll = mesh(new THREE.BoxGeometry(0.003, 0.03, 0.004), lnM); ll.castShadow = false; ll.rotation.z = 0.35*s;
          ll.position.set(0.04*s, -0.07, faceZ(0.04*s, -0.07) - 0.0008); head.add(ll); });
        rig.headBias = -0.07; rig.spineBias = 0.12;   /* a slight stoop */
      }
    } else {
      var noseH = sphere(0.022, M.skinDark); noseH.scale.set(0.8, 1.25, 1); noseH.position.set(0, -0.03, faceZ(0, -0.03) + 0.006); head.add(noseH);
    }
    var mouthY = -0.094, mouthZ = faceZ(0, mouthY) + 0.004;
    var arcWrap = new THREE.Group(); arcWrap.position.set(0, mouthY, mouthZ);
    var arc = new THREE.Mesh(new THREE.TorusGeometry(0.036, 0.0065, 8, 24, Math.PI), M.lip);
    arc.rotation.z = Math.PI; arcWrap.add(arc); head.add(arcWrap); rig.arcWrap = arcWrap;
    var open = new THREE.Mesh(new THREE.SphereGeometry(0.028, 20, 14), M.mouth);
    open.position.set(0, mouthY - 0.012, mouthZ - 0.004); head.add(open); rig.open = open;
    if(v2 && !chintu){                                 /* cheeks that lift with a smile, a tongue inside an open mouth */
      rig.cheeks = [-1,1].map(function(s){
        var ck = sphere(0.03, M.skin); ck.scale.set(1.15, 0.7, 0.5); ck.castShadow = false;
        var cy = -0.042, cx = 0.072*s; ck.position.set(cx, cy, faceZ(cx, cy) - 0.026); head.add(ck);
        return {m:ck, y:cy, z:ck.position.z};
      });
      var tng = sphere(0.016, mat(0xC4505A, 0.45)); tng.scale.set(1.3, 0.45, 0.35); tng.castShadow = false; tng.visible = false; head.add(tng); rig.tongue = tng;
    }
    if(woman || kind === 'hoodie' || kind === 'oldman'){   /* shaped lips that smile, frown and part while speaking */
      var lipMat = riya ? M.lips : woman ? mat(aunty ? 0xA8404E : 0xC24B60, 0.45) : kind === 'oldman' ? mat(0xA8655A, 0.5) : mat(0xB4705F, 0.45);
      lipMat.side = THREE.DoubleSide;
      rig.lipR = {faceZ: faceZ, y0: mouthY - 0.008, up: lipGrid(28, 5, lipMat), lo: lipGrid(28, 5, lipMat),
                  in_: lipGrid(28, 2, M.mouth), teeth: lipGrid(20, 2, M.white), thin: woman ? (riya ? 1 : 0.9) : kind === 'oldman' ? 0.6 : 0.72};
      ['up', 'lo', 'in_', 'teeth'].forEach(function(k){ head.add(rig.lipR[k]); });
    }
    if(woman){
      var lips = mesh(new THREE.SphereGeometry(0.02, 20, 14), M.lips); lips.castShadow = false; lips.visible = false;
      lips.scale.set(1.45, 0.55, 0.3); lips.position.set(0, mouthY - 0.012, mouthZ - 0.003); head.add(lips);
      var blushM = new THREE.MeshStandardMaterial({color:col(0xF07F96), roughness:0.9, transparent:true, opacity:0.38});
      [-1,1].forEach(function(s){
        var bl = new THREE.Mesh(new THREE.SphereGeometry(0.026, 18, 12), blushM);
        bl.scale.set(1, 0.7, 0.2); bl.position.set(0.088*s, -0.05, faceZ(0.088*s, -0.05) - 0.001); bl.rotation.y = 0.5*s; head.add(bl);
      });
    }

    /* arms */
    function arm(s){
      var sh = new THREE.Group(); sh.position.set((woman ? 0.215*(aunty ? 1.32 : 1) : 0.25)*s, woman && v2 ? 0.385 : 0.40, 0); spine.add(sh);
      if(aunty) sh.scale.set(1.3, 1, 1.3);
      var el = new THREE.Group();
      if(riya){
        if(v2){                                        /* shoulder, tapered upper arm, elbow, tapered forearm, slim wrist */
          var capR = sphere(0.045, M.skin); capR.scale.set(1, 0.85, 0.95); sh.add(capR);
          var uaR = mesh(new THREE.CylinderGeometry(0.046, 0.036, 0.23, 18), M.skin); uaR.position.y = -0.115; sh.add(uaR);
          el.position.y = -0.23; sh.add(el); el.add(sphere(0.036, M.skin));
          var faR = mesh(new THREE.CylinderGeometry(0.036, 0.027, 0.2, 18), M.skin); faR.position.y = -0.1; el.add(faR);
        } else {
        sh.add(capsule(0.045, 0.23, M.skin));
        el.position.y = -0.23; sh.add(el);
        el.add(capsule(0.038, 0.2, M.skin));
        }
        if(s > 0){ var br = mesh(new THREE.TorusGeometry(0.041, 0.006, 8, 20), M.gold); br.rotation.x = Math.PI/2; br.position.y = -0.185; el.add(br); }
        var HD = ChintuDesign.hand(el, s, -0.21, 0.25, M.skin);
      } else if(woman){
        if(v2){                                        /* a puffed blouse sleeve with a hem, elbow, tapered forearm */
          var capW = sphere(0.05, M.blouse); capW.scale.set(1, 0.8, 0.95); capW.position.y = -0.008; sh.add(capW);
          var slW = mesh(new THREE.CylinderGeometry(0.052, 0.047, 0.15, 18), M.blouse); slW.position.y = -0.075; sh.add(slW);
          var hmW = mesh(new THREE.TorusGeometry(0.047, 0.006, 6, 20), M.gold); hmW.rotation.x = Math.PI/2; hmW.position.y = -0.15; sh.add(hmW);
          var uaW = mesh(new THREE.CylinderGeometry(0.04, 0.037, 0.09, 16), M.skin); uaW.position.y = -0.19; sh.add(uaW);
          el.position.y = -0.23; sh.add(el); el.add(sphere(0.037, M.skin));
          var faW = mesh(new THREE.CylinderGeometry(0.037, 0.028, 0.2, 18), M.skin); faW.position.y = -0.1; el.add(faW);
        } else {
        sh.add(capsule(0.048, 0.23, M.blouse));
        el.position.y = -0.23; sh.add(el);
        el.add(capsule(0.04, 0.2, M.skin));
        }
        var cuffW = mesh(new THREE.CylinderGeometry(0.05, 0.05, 0.03, 18), M.gold); cuffW.position.y = -0.005; el.add(cuffW);
        var bangle = mesh(new THREE.TorusGeometry(0.043, 0.007, 8, 20), M.gold); bangle.rotation.x = Math.PI/2; bangle.position.y = -0.185; el.add(bangle);
        var HD = ChintuDesign.hand(el, s, -0.21, aunty ? 0.27 : 0.255, M.skin);
      } else if(chintu){                               /* short sleeves, bare forearms */
        var sleeve = mesh(new THREE.CylinderGeometry(0.058, 0.061, 0.13, 18), M.hoodie); sleeve.position.y = -0.05; sh.add(sleeve);
        var shTop = sphere(0.06, M.hoodie); shTop.position.y = 0.004; sh.add(shTop);
        var hem = mesh(new THREE.TorusGeometry(0.058, 0.006, 6, 20), M.hoodieDark); hem.rotation.x = Math.PI/2; hem.position.y = -0.115; sh.add(hem);
        sh.add(capsule(0.048, 0.24, M.skin));
        el.position.y = -0.24; sh.add(el);
        el.add(capsule(0.044, 0.21, M.skin));
        var HD = ChintuDesign.hand(el, s, -0.215, 0.28, M.skin);
        if(s > 0){ var watch = mesh(new THREE.TorusGeometry(0.046, 0.01, 8, 20), M.hoodieDark); watch.rotation.x = Math.PI/2; watch.position.y = -0.2; el.add(watch); }
      } else if(body2 && M.tee){                       /* a T-shirt: a short sleeve over the deltoid, bare arms below */
        var dlT = sphere(0.064, M.hoodie); dlT.scale.set(1, 0.9, 1); dlT.position.y = -0.02; sh.add(dlT);
        var slT = mesh(new THREE.CylinderGeometry(0.064, 0.06, 0.13, 20), M.hoodie); slT.position.y = -0.065; sh.add(slT);
        var hmT = mesh(new THREE.TorusGeometry(0.06, 0.006, 6, 20), M.hoodieDark); hmT.rotation.x = Math.PI/2; hmT.position.y = -0.13; sh.add(hmT);
        var uaT = mesh(new THREE.CylinderGeometry(0.052, 0.045, 0.13, 18), M.skin); uaT.position.y = -0.18; sh.add(uaT);
        el.position.y = -0.24; sh.add(el); el.add(sphere(0.046, M.skin));
        var faT = mesh(new THREE.CylinderGeometry(0.046, 0.036, 0.21, 18), M.skin); faT.position.y = -0.105; el.add(faT);
        var HD = ChintuDesign.hand(el, s, -0.225, 0.3, M.skin);
      } else if(body2){                                /* deltoid, tapered upper arm, elbow, tapered forearm, ribbed cuff */
        var dl = sphere(0.063, M.hoodie); dl.scale.set(1, 0.9, 1); dl.position.y = -0.02; sh.add(dl);
        var ua = mesh(new THREE.CylinderGeometry(0.062, 0.052, 0.24, 20), M.hoodie); ua.position.y = -0.12; sh.add(ua);
        el.position.y = -0.24; sh.add(el);
        el.add(sphere(0.053, M.hoodie));
        var fa = mesh(new THREE.CylinderGeometry(0.052, 0.045, 0.2, 20), M.hoodie); fa.position.y = -0.1; el.add(fa);
        [-0.03, -0.06].forEach(function(y){ var wr = mesh(new THREE.TorusGeometry(0.052, 0.004, 6, 20), M.hoodieDark); wr.rotation.x = Math.PI/2; wr.position.y = y; el.add(wr); });
        var cuffV = mesh(new THREE.CylinderGeometry(0.047, 0.044, 0.04, 18), M.hoodieDark); cuffV.position.y = -0.205; el.add(cuffV);
        var wrist = mesh(new THREE.CylinderGeometry(0.034, 0.036, 0.04, 14), M.skin); wrist.position.y = -0.225; el.add(wrist);
        var HD = ChintuDesign.hand(el, s, -0.235, 0.3, M.skin);
      } else {
        sh.add(capsule(0.058, 0.24, M.hoodie));
        el.position.y = -0.24; sh.add(el);
        el.add(capsule(0.052, 0.21, M.hoodie));
        var cuff = mesh(new THREE.CylinderGeometry(0.056, 0.056, 0.04, 18), M.hoodieDark); cuff.position.y = -0.21; el.add(cuff);
        var HD = ChintuDesign.hand(el, s, -0.225, 0.3, M.skin);
      }
      return {sh:sh, el:el, hand:HD};
    }
    if(woman) M.hoodie.vertexColors = true;
    J.armL = arm(1); J.armR = arm(-1);

    /* legs */
    function leg(s){
      var hip = new THREE.Group(); hip.position.set((woman ? 0.085*(aunty ? 1.3 : 1) : 0.095)*s, 0, 0); root.add(hip);
      if(aunty) hip.scale.set(1.3, 1, 1.3);
      hip.add(capsule(woman ? 0.07 : 0.078, 0.36, M.jeans));
      var knee = new THREE.Group(); knee.position.y = -0.36; hip.add(knee);
      knee.add(capsule(woman ? 0.055 : 0.066, 0.34, M.jeans));
      var shoe = sphere(woman ? 0.062 : 0.07, M.shoe);
      if(riya){ shoe.scale.set(0.8, 0.5, 1.6); shoe.position.set(0, -0.395, 0.05);
        var heel = mesh(new THREE.CylinderGeometry(0.008, 0.006, 0.07, 10), M.shoe); heel.position.set(0, -0.415, -0.035); knee.add(heel); }
      else if(woman){ shoe.scale.set(0.95, 0.55, 1.75); shoe.position.set(0, -0.39, 0.04); }
      else { shoe.scale.set(1, 0.62, 1.9); shoe.position.set(0, -0.385, 0.05); }
      knee.add(shoe);
      if(chintu){ var tab = sphere(0.03, M.accent); tab.scale.set(0.9, 0.7, 0.4); tab.position.set(0, -0.37, -0.075); knee.add(tab); }
      if(chintu){ var csole = sphere(0.07, M.sole); csole.scale.set(1.06, 0.27, 2.0); csole.position.set(0, -0.41, 0.05); knee.add(csole); }
      var sole = chintu ? new THREE.Object3D() : woman ? mesh(new THREE.BoxGeometry(0.1, 0.02, 0.2), M.sole) : mesh(new THREE.BoxGeometry(0.125, 0.025, 0.25), M.sole);
      sole.position.set(0, -0.425, woman ? 0.04 : 0.05); knee.add(sole);
      return {hip:hip, knee:knee};
    }
    J.legL = leg(1); J.legR = leg(-1);
    if(woman) rig.SK = buildSkirt(root, riya, M.sariHex);
    if(aunty){ rig.SK.mesh.scale.set(1.45, 1, 1.4); pelvis.scale.x *= 1.4; pelvis.scale.z *= 1.3; }

    if(chintu){                                        /* the face rig from his design replaces the generic face */
      head.children.forEach(function(c){ c.visible = false; });
      rig.dz = ChintuDesign.head(head, 0.25, M.skin); rig.neck.visible = true; rig.neck.material.color.copy(M.skin.color).multiplyScalar(0.86);
      rig.eyes = []; rig.brows = [];
    }

    /* props held in the right hand (shown for phone, tea, book and snack actions) */
    var handY = woman ? -0.255 : -0.275, P = {}; rig.handY = handY;
    P.phone = new THREE.Group();
    var ph = mesh(new THREE.BoxGeometry(0.085, 0.17, 0.014), mat(0x2e323e, 0.3));      /* real-sized phone */
    var scr = new THREE.Mesh(new THREE.PlaneGeometry(0.077, 0.16), new THREE.MeshBasicMaterial({color:col(0x7fc8f5)}));
    scr.position.z = 0.0075; ph.add(scr);
    var camMod = mesh(new THREE.BoxGeometry(0.03, 0.034, 0.006), mat(0x15171d, 0.3));
    camMod.position.set(-0.022, 0.058, -0.009); ph.add(camMod);
    [[-0.028, 0.066], [-0.028, 0.05], [-0.016, 0.058]].forEach(function(q){
      var lens = new THREE.Mesh(new THREE.CylinderGeometry(0.0055, 0.0055, 0.004, 14), mat(0x050608, 0.1));
      lens.rotation.x = Math.PI/2; lens.position.set(q[0], q[1], -0.0125); ph.add(lens);
    });
    P.phone.add(ph);
    P.cup = new THREE.Group();
    var cup = mesh(new THREE.CylinderGeometry(0.032, 0.026, 0.07, 20), mat(0xf4f1ea, 0.4));
    var tea = new THREE.Mesh(new THREE.CircleGeometry(0.029, 20), mat(0xa8683a, 0.5)); tea.rotation.x = -Math.PI/2; tea.position.y = 0.03;
    var handle = mesh(new THREE.TorusGeometry(0.018, 0.005, 8, 16), mat(0xf4f1ea, 0.4)); handle.position.x = 0.035;
    P.cup.add(cup, tea, handle);
    P.book = new THREE.Group();
    var cover = mesh(new THREE.BoxGeometry(0.17, 0.22, 0.025), mat(0xc0392b, 0.6));
    var pages = mesh(new THREE.BoxGeometry(0.16, 0.21, 0.02), mat(0xfaf6ea, 0.8)); pages.position.z = 0.004;
    P.book.add(cover, pages);
    P.snack = mesh(new THREE.SphereGeometry(0.035, 16, 12), mat(0xe8b54a, 0.6));
    P.cuffs = new THREE.Group();                      /* handcuffs round both wrists, joined by a short chain */
    var cufM = mat(0xB8BCC4, 0.25); cufM.metalness = 0.9;
    [-0.045, 0.045].forEach(function(x){ var r = mesh(new THREE.TorusGeometry(0.045, 0.009, 8, 24), cufM); r.rotation.x = Math.PI/2; r.position.set(x, 0.05, 0); P.cuffs.add(r); });
    var chn = mesh(new THREE.CylinderGeometry(0.005, 0.005, 0.05, 8), cufM); chn.rotation.z = Math.PI/2; chn.position.y = 0.05; P.cuffs.add(chn);
    P.cig = new THREE.Group();                         /* a cigarette between the fingers, its tip glowing, smoke rising */
    var cigB = mesh(new THREE.CylinderGeometry(0.0075, 0.0075, 0.085, 12), mat(0xf6f3ec, 0.6)); cigB.rotation.z = Math.PI/2; P.cig.add(cigB);
    var cigF = mesh(new THREE.CylinderGeometry(0.0078, 0.0078, 0.025, 12), mat(0xd08a3c, 0.6)); cigF.rotation.z = Math.PI/2; cigF.position.x = 0.052; P.cig.add(cigF);
    var cigT = new THREE.Mesh(new THREE.SphereGeometry(0.0085, 10, 8), new THREE.MeshBasicMaterial({color:col(0xff5a1e)}));
    cigT.position.x = -0.045; P.cig.add(cigT);
    P.cig.scale.setScalar(1.35); P.cig.userData.smoke = [];
    for(var si = 0; si < 5; si++){
      var puff = new THREE.Mesh(new THREE.SphereGeometry(0.02, 12, 10),
        new THREE.MeshStandardMaterial({color:col(0xb4b9c2), roughness:1, transparent:true, opacity:0.85, depthWrite:false}));
      puff.userData.i = si; P.cig.add(puff); P.cig.userData.smoke.push(puff);
    }
    P.gbag = new THREE.Group();                       /* a black garbage bag hanging from the fist, its neck twisted */
    var gbM = mat(0x16171b, 0.25);
    var gb = mesh(new THREE.SphereGeometry(0.15, 22, 16), gbM); gb.scale.set(1, 1.25, 0.85); gb.position.y = -0.24; P.gbag.add(gb);
    [[0.07,-0.2,0.05,0.07],[-0.08,-0.3,0.04,0.08],[0.02,-0.36,-0.06,0.09]].forEach(function(q){
      var lump = mesh(new THREE.SphereGeometry(q[3], 14, 10), gbM); lump.position.set(q[0], q[1], q[2]); P.gbag.add(lump); });
    var gneck = mesh(new THREE.CylinderGeometry(0.012, 0.045, 0.09, 12), gbM); gneck.position.y = -0.06; P.gbag.add(gneck);
    var gtie = mesh(new THREE.TorusGeometry(0.018, 0.006, 6, 12), mat(0xd0b030, 0.5)); gtie.rotation.x = Math.PI/2; gtie.position.y = -0.03; P.gbag.add(gtie);
    function jhola(){                                  /* a cloth shopping thaila hanging from the fist, full of sabzi */
      var g = new THREE.Group(), cloth = mat(0xc9a56a, 0.85), band = mat(0x2f7a4a, 0.8), red = mat(0xd8301e, 0.35);
      var body = mesh(new THREE.BoxGeometry(0.27, 0.3, 0.1), cloth); body.position.y = -0.27; g.add(body);
      var bulge = mesh(new THREE.SphereGeometry(0.135, 18, 12), cloth); bulge.scale.set(1, 0.5, 0.55); bulge.position.y = -0.41; g.add(bulge);
      var stripe = mesh(new THREE.BoxGeometry(0.272, 0.045, 0.102), band); stripe.position.y = -0.3; g.add(stripe);
      [-1, 1].forEach(function(s){                    /* the two cloth handles up to the hand */
        var hnd = mesh(new THREE.TorusGeometry(0.075, 0.011, 8, 16, Math.PI), cloth);
        hnd.position.set(0, -0.12, s*0.035); hnd.scale.set(1, 1.25, 1); g.add(hnd); });
      [[-0.07, 0.03], [0.03, -0.02], [0.09, 0.02]].forEach(function(q){     /* tomatoes on top */
        var tm = mesh(new THREE.SphereGeometry(0.036, 14, 10), red); tm.scale.y = 0.85; tm.position.set(q[0], -0.1, q[1]); g.add(tm); });
      for(var k = 0; k < 7; k++){                     /* a bunch of dhaniya sticking out */
        var st = mesh(new THREE.ConeGeometry(0.018, 0.11, 6), mat(0x3e9c3a, 0.7));
        st.position.set(-0.02 + 0.012*k - 0.04, -0.06, -0.02); st.rotation.z = (k - 3)*0.12; g.add(st); }
      var milk = mesh(new THREE.BoxGeometry(0.07, 0.09, 0.04), mat(0xf4f6fa, 0.4)); milk.position.set(0.05, -0.09, -0.03); milk.rotation.z = 0.2; g.add(milk);
      return g;
    }
    P.jhola = jhola();
    P.mic = new THREE.Group();                        /* a handheld stage microphone, the head up at the mouth */
    var mh = mesh(new THREE.CylinderGeometry(0.02, 0.014, 0.2, 14), mat(0x18181c, 0.35)); mh.position.set(0, 0.02, 0.05); P.mic.add(mh);
    var mb = mesh(new THREE.SphereGeometry(0.036, 16, 12), mat(0x9aa0a8, 0.3)); mb.position.set(0, -0.1, 0.05); P.mic.add(mb);
    P.rose = new THREE.Group();                       /* a single red rose on a long stem, held out (the head beyond the fist) */
    (function(){
      var stemM = mat(0x2f7d32, 0.6), petal = mat(0xd0142c, 0.45), petal2 = mat(0xa80c22, 0.5);
      var st = mesh(new THREE.CylinderGeometry(0.008, 0.008, 0.34, 8), stemM); st.position.set(0, -0.08, 0.05); P.rose.add(st);
      var bud = mesh(new THREE.SphereGeometry(0.042, 16, 12), petal); bud.scale.set(1, 1.15, 1); bud.position.set(0, -0.27, 0.05); P.rose.add(bud);
      for(var i = 0; i < 5; i++){                      /* the outer petals opening around the bud */
        var pt = mesh(new THREE.SphereGeometry(0.03, 10, 8), i % 2 ? petal2 : petal);
        var a = i/5*Math.PI*2; pt.scale.set(1, 1.2, 0.55);
        pt.position.set(Math.cos(a)*0.036, -0.25, 0.05 + Math.sin(a)*0.036); pt.rotation.y = -a; P.rose.add(pt);
      }
      var sep = mesh(new THREE.ConeGeometry(0.03, 0.04, 6), stemM); sep.position.set(0, -0.215, 0.05); P.rose.add(sep);
      [[-1, -0.1], [1, -0.02]].forEach(function(q){    /* two leaves on the stem */
        var lf = mesh(new THREE.SphereGeometry(0.03, 10, 6), stemM); lf.scale.set(1.5, 0.35, 0.8);
        lf.position.set(q[0]*0.03, q[1], 0.05); lf.rotation.z = q[0]*0.5; P.rose.add(lf);
      });
    })();
    P.dabba = new THREE.Group();                      /* a glass achaar jar with a red lid */
    var jar = mesh(new THREE.CylinderGeometry(0.075, 0.075, 0.17, 20), new THREE.MeshStandardMaterial({color:col('#d9a23a'), roughness:0.25, transparent:true, opacity:0.92}));
    jar.position.set(0, 0.06, 0.06); P.dabba.add(jar);
    var lid = mesh(new THREE.CylinderGeometry(0.078, 0.078, 0.04, 20), mat(0xc0281e, 0.4)); lid.position.set(0, 0.165, 0.06); P.dabba.add(lid);
    var lbl = mesh(new THREE.CylinderGeometry(0.077, 0.077, 0.06, 20, 1, true), mat(0xf4ead0, 0.7)); lbl.position.set(0, 0.05, 0.06); P.dabba.add(lbl);
    P.tomato = new THREE.Group();                     /* one tomato held up between the fingers */
    var tom = mesh(new THREE.SphereGeometry(0.045, 18, 14), mat(0xdc3220, 0.3)); tom.scale.y = 0.84; tom.position.set(0, -0.02, 0.05); P.tomato.add(tom);
    var cal = mesh(new THREE.ConeGeometry(0.022, 0.012, 5), mat(0x3c8a2e, 0.6)); cal.position.set(0, 0.018, 0.05); P.tomato.add(cal);
    P.torch = new THREE.Group();                      /* a torch pointing ahead, switched on: lens glow and a soft beam */
    var tb = mesh(new THREE.CylinderGeometry(0.02, 0.024, 0.17, 14), mat(0x2b2f36, 0.4)); tb.rotation.x = Math.PI/2; P.torch.add(tb);
    var th_ = mesh(new THREE.CylinderGeometry(0.034, 0.024, 0.045, 16), mat(0x3a3f48, 0.3)); th_.rotation.x = Math.PI/2; th_.position.z = 0.1; P.torch.add(th_);
    var tl = new THREE.Mesh(new THREE.CircleGeometry(0.03, 16), new THREE.MeshBasicMaterial({color:col(0xfff6c8)})); tl.position.z = 0.124; P.torch.add(tl);
    var beam = new THREE.Mesh(new THREE.ConeGeometry(0.32, 1.4, 24, 1, true),
      new THREE.MeshBasicMaterial({color:col(0xfff3b0), transparent:true, opacity:0.16, depthWrite:false, side:THREE.DoubleSide}));
    beam.rotation.x = -Math.PI/2; beam.position.z = 0.82; P.torch.add(beam);
    P.tiffin = new THREE.Group();                     /* a stacked steel tiffin carried by its handle */
    var stM = mat(0xc9ced6, 0.22); stM.metalness = 0.85;
    for(var ti = 0; ti < 3; ti++){ var tier = mesh(new THREE.CylinderGeometry(0.075, 0.075, 0.07, 24), stM); tier.position.y = -0.17 - ti*0.075; P.tiffin.add(tier); }
    var tlid = mesh(new THREE.SphereGeometry(0.075, 20, 10, 0, Math.PI*2, 0, Math.PI/2), stM); tlid.scale.y = 0.35; tlid.position.y = -0.135; P.tiffin.add(tlid);
    var thd = mesh(new THREE.TorusGeometry(0.06, 0.008, 8, 20, Math.PI), stM); thd.position.y = -0.12; P.tiffin.add(thd);
    for(var pk in P){
      P[pk].position.set(0, handY - 0.03, 0.06); P[pk].visible = false; J.armR.el.add(P[pk]);
    }
    P.book.position.set(-0.06, handY - 0.02, 0.09); P.book.rotation.x = -Math.PI/2;
    P.torch.rotation.x = Math.PI/2; P.torch.position.set(0, handY - 0.02, 0.02);   /* along the forearm, out of the fist */
    rig.props = P;
    rig.toolL = new THREE.Group();                    /* a screwdriver in the other hand */
    var tgrip = mesh(new THREE.CylinderGeometry(0.022, 0.02, 0.1, 10), mat(0xe8b020, 0.5)); tgrip.rotation.x = Math.PI/2; tgrip.position.z = 0.02; rig.toolL.add(tgrip);
    var tsh = mesh(new THREE.CylinderGeometry(0.006, 0.006, 0.14, 8), mat(0xc8ccd2, 0.25)); tsh.rotation.x = Math.PI/2; tsh.position.z = 0.14; rig.toolL.add(tsh);
    rig.toolL.position.set(0, handY - 0.02, 0.0); rig.toolL.visible = false; J.armL.el.add(rig.toolL);
    rig.jholaL = jhola();                             /* the second thaila, in the other hand */
    rig.jholaL.position.set(0, handY - 0.03, 0.06); rig.jholaL.visible = false; J.armL.el.add(rig.jholaL);
    /* during a phone call the phone sits against the cheek (parented to the head, placed from the hand each frame),
       a bit bigger and in a bright case so it reads clearly at small sizes */
    var ep = new THREE.Group();
    var epb = mesh(new THREE.BoxGeometry(0.09, 0.18, 0.016), mat(0x1e88e5, 0.35));
    var eps = new THREE.Mesh(new THREE.PlaneGeometry(0.078, 0.165), new THREE.MeshBasicMaterial({color:col(0x10131a)}));
    eps.position.z = 0.0085; epb.add(eps);
    ep.add(epb); ep.visible = false; J.head.add(ep); rig.earPhone = ep;

    /* face effects: tears, sweat drop, anger mark, blush */
    var FX = {tears:[], sweat:null, anger:null, blush:[]};
    var tearM = new THREE.MeshStandardMaterial({color:col(0x6fc3f7), roughness:0.15, transparent:true, opacity:0.9});
    [-1,1].forEach(function(s){
      for(var i = 0; i < 2; i++){
        var tdrop = new THREE.Mesh(new THREE.SphereGeometry(0.011, 12, 10), tearM); tdrop.scale.y = 1.4;
        tdrop.userData = {side:s, i:i}; tdrop.visible = false; head.add(tdrop); FX.tears.push(tdrop);
      }
    });
    FX.faceZ = faceZ; FX.eyeX = woman ? 0.06 : 0.058; FX.eyeY = woman ? 0.016 : 0.02;
    if(rig.dz){ FX.faceZ = rig.dz.faceZ; FX.eyeX = rig.dz.eyeX; FX.eyeY = rig.dz.eyeY; }
    var bex = -FX.eyeX, bey = FX.eyeY;                 /* a black eye (beaten up), round the right eye */
    var be = new THREE.Mesh(new THREE.SphereGeometry(0.042, 20, 14),
      new THREE.MeshStandardMaterial({color:col(0x4A2546), roughness:0.8, transparent:true, opacity:0.85}));
    be.scale.set(1.1, 0.95, 0.25); be.position.set(bex, bey, FX.faceZ(bex, bey) - 0.004); be.visible = false; head.add(be); FX.blackEye = be;
    var sw = new THREE.Group();
    var swb = new THREE.Mesh(new THREE.SphereGeometry(0.02, 14, 12), tearM);
    var swt = new THREE.Mesh(new THREE.ConeGeometry(0.0195, 0.035, 14), tearM); swt.position.y = 0.024;
    sw.add(swb, swt); sw.position.set(RX*0.92, 0.1, 0.06); sw.visible = false; head.add(sw); FX.sweat = sw;
    var ang = new THREE.Group(), angM = new THREE.MeshBasicMaterial({color:col(0xe53935)});
    [[1,1],[1,-1],[-1,1],[-1,-1]].forEach(function(q){
      var bar = new THREE.Mesh(new THREE.BoxGeometry(0.03, 0.009, 0.004), angM);
      bar.position.set(q[0]*0.016, q[1]*0.016, 0); bar.rotation.z = q[0]*q[1] > 0 ? 0.6 : -0.6; ang.add(bar);
    });
    ang.position.set(RX*0.5, 0.105, faceZ(RX*0.5, 0.105) + 0.025); ang.visible = false; head.add(ang); FX.anger = ang;
    var blM = new THREE.MeshStandardMaterial({color:col(0xf06292), roughness:0.9, transparent:true, opacity:0.55});
    [-1,1].forEach(function(s){
      var bl = new THREE.Mesh(new THREE.SphereGeometry(0.027, 16, 10), blM);
      bl.scale.set(1.1, 0.6, 0.2); bl.position.set(0.09*s, -0.045, faceZ(0.09*s, -0.045)); bl.rotation.y = 0.5*s;
      bl.visible = false; head.add(bl); FX.blush.push(bl);
    });
    rig.fx = FX;
    if(bandage && rig.dz){                             /* Chintu: wrapped on his own head shape (unit sphere in the head group) */
      var clothC = new THREE.MeshStandardMaterial({color:col(0xF4F1EA), roughness:0.95, side:THREE.DoubleSide});
      var bandC = new THREE.Group(); bandC.position.set(0, BANDC[0], BANDC[4]); bandC.rotation.x = BANDC[5]; rig.dz.h.add(bandC); rig.bandage = bandC;
      var prof = [], hb = BANDC[1]/2, th = 0.045;      /* one solid, rounded ring of cloth (a lathe of a rounded slab) */
      for(var pi = 0; pi <= 16; pi++){ var u = pi/16, y = -hb + u*2*hb, r = BANDC[3] + (BANDC[2] - BANDC[3])*u;
        prof.push(new THREE.Vector2(r + th*Math.sqrt(Math.max(0, 1 - Math.pow(2*u - 1, 8))), y)); }
      for(var pj = 16; pj >= 0; pj--){ var u2 = pj/16; prof.push(new THREE.Vector2(BANDC[3] + (BANDC[2] - BANDC[3])*u2 - 0.01, -hb + u2*2*hb)); }
      var ring = new THREE.Mesh(new THREE.LatheGeometry(prof, 72), clothC); ring.castShadow = true; bandC.add(ring);
      var foldM = new THREE.MeshStandardMaterial({color:col(0xD9D4C8), roughness:1});
      [-0.07, 0.06].forEach(function(y){               /* the edges of the turns: soft creases round the band */
        var f = new THREE.Mesh(new THREE.TorusGeometry(1, 0.006, 6, 72), foldM); f.rotation.x = Math.PI/2;
        f.scale.setScalar(BANDC[3] + (BANDC[2] - BANDC[3])*(y/BANDC[1] + 0.5) + th - 0.002); f.position.y = y; bandC.add(f); });
      var spotC = new THREE.Mesh(new THREE.CircleGeometry(1, 24), new THREE.MeshStandardMaterial({color:col(0xB3262A), roughness:0.9, transparent:true, opacity:0.8}));
      var ra = (BANDC[2] + BANDC[3])/2 + 0.05, an = 0.35; spotC.scale.set(0.12, 0.09, 1);
      spotC.position.set(Math.sin(an)*ra, 0.01, Math.cos(an)*ra); spotC.rotation.y = an; spotC.rotation.x = -0.15; bandC.add(spotC);
      var knotC = new THREE.Mesh(new THREE.SphereGeometry(0.09, 14, 10), clothC); knotC.position.set(-0.25, 0, -1.12); bandC.add(knotC);
      [-1, 1].forEach(function(s){
        var tl = new THREE.Mesh(new THREE.PlaneGeometry(0.1, 0.38), clothC); tl.position.set(-0.25 + s*0.07, -0.2, -1.15);
        tl.rotation.set(0.3, Math.PI, s*0.3); bandC.add(tl); });
      bandage = false;
    }
    if(bandage){                                       /* a white cloth bandage wrapped round the forehead, a red spot, a knot at the back */
      root.updateMatrixWorld(true);
      var bb = new THREE.Box3(), vv = new THREE.Vector3();
      head.traverse(function(o){
        if(!o.isMesh) return; var vis = true, q = o; while(q && q !== head){ if(!q.visible) vis = false; q = q.parent; }
        if(!vis || !o.geometry.attributes.position) return;
        var pa = o.geometry.attributes.position;
        for(var i = 0; i < pa.count; i += 3){ vv.fromBufferAttribute(pa, i).applyMatrix4(o.matrixWorld); head.worldToLocal(vv); bb.expandByPoint(vv); }
      });
      var hh = bb.max.y - bb.min.y, cy = bb.min.y + hh*BANDAGE_Y, rx = (bb.max.x - bb.min.x)/2*BANDAGE_R[0], rz = (bb.max.z - bb.min.z)/2*BANDAGE_R[1], czb = (bb.max.z + bb.min.z)/2 + BANDAGE_R[2];
      var clothM = new THREE.MeshStandardMaterial({color:col(0xF4F1EA), roughness:0.95, side:THREE.DoubleSide});
      var band = new THREE.Group(); band.position.set(0, cy, czb); band.rotation.x = BANDAGE_TILT; head.add(band); rig.bandage = band;
      for(var lyr = 0; lyr < 3; lyr++){
        var cyl = new THREE.Mesh(new THREE.CylinderGeometry(1, 1.03, hh*0.075, 48, 1, true), clothM);
        cyl.scale.set(rx*(1 + lyr*0.025), 1, rz*(1 + lyr*0.025)); cyl.position.y = (lyr - 1)*hh*0.045; cyl.rotation.y = lyr*0.7;
        cyl.castShadow = true; band.add(cyl);
      }
      var spot = new THREE.Mesh(new THREE.CircleGeometry(1, 20), new THREE.MeshStandardMaterial({color:col(0xB3262A), roughness:0.9, transparent:true, opacity:0.85}));
      var sa = 0.45; spot.scale.set(hh*0.05, hh*0.04, 1); spot.position.set(Math.sin(sa)*rx*1.08, hh*0.01, Math.cos(sa)*rz*1.08); spot.rotation.y = sa; band.add(spot);
      [-1, 1].forEach(function(s){                     /* the knot's two loose ends at the back */
        var tail = new THREE.Mesh(new THREE.PlaneGeometry(hh*0.06, hh*0.2), clothM);
        tail.position.set(s*rx*0.25, -hh*0.08, -rz*1.06); tail.rotation.set(0.25, Math.PI, s*0.35); band.add(tail);
      });
      var knot = new THREE.Mesh(new THREE.SphereGeometry(hh*0.045, 12, 10), clothM); knot.position.set(0, 0, -rz*1.07); band.add(knot);
    }
    return rig;
  }

  /* ---------------------------------------------------------------- sari skirt (follows the legs) */

  /* ---------------------------------------------------------------- shaped lips (Riya)
     A strip of rows x cols points; each frame its points are placed between a top edge and a bottom edge on the face. */
  function lipGrid(cols, rows, m){
    var g = new THREE.BufferGeometry(), idx = [];
    g.setAttribute('position', new THREE.BufferAttribute(new Float32Array(cols*rows*3), 3));
    for(var i = 0; i < cols - 1; i++) for(var j = 0; j < rows - 1; j++){
      var a = j*cols + i, b = a + 1, c = a + cols, d = c + 1;
      idx.push(a, c, b, b, c, d);
    }
    g.setIndex(idx);
    var x = new THREE.Mesh(g, m); x.userData = {cols:cols, rows:rows}; x.frustumCulled = false; x.castShadow = false;
    return x;
  }
  function placeLip(L, msh, W, top, bot, bulge, dz){
    var c = msh.userData.cols, r = msh.userData.rows, p = msh.geometry.attributes.position.array, k = 0;
    for(var j = 0; j < r; j++) for(var i = 0; i < c; i++){
      var u = -1 + 2*i/(c - 1), v = j/(r - 1), x = u*W, y = L.y0 + top(u)*(1 - v) + bot(u)*v;
      p[k++] = x; p[k++] = y; p[k++] = L.faceZ(x, y) + dz + (L.pz || 0)*(1 - u*u) + bulge(u)*Math.sin(Math.PI*v);
    }
    msh.geometry.attributes.position.needsUpdate = true;
    msh.geometry.computeVertexNormals();
  }
  function shapeLips(L, curve, open, vow){
    var o = Math.min(1, Math.max(0, open)), sm = Math.max(-1, Math.min(1, curve));
    /* the vowel being said: wide and flatter for e/i, narrow, round and pushed forward for o/u, plain open for a */
    var wide = o > 0.04 ? Math.max(0, vow || 0) : 0, rnd = o > 0.04 ? Math.max(0, -(vow || 0)) : 0;
    var W = 0.031*(1 + 0.12*Math.max(0, sm) - 0.28*o)*(1 + 0.24*wide - 0.34*rnd);  /* a smile widens the mouth, an open "O" narrows it */
    L.pz = 0.0055*rnd;
    var lift = function(u){ return sm*0.0075*u*u + (sm < 0 ? sm*0.002*(1 - u*u) : 0) + 0.003*wide*u*u; };
    var gp = 0.8 - 0.45*rnd;
    var gap = function(u){ return 0.017*o*(1 - 0.42*wide + 0.12*rnd)*Math.pow(1 - u*u, gp); };       /* half the opening */
    var bow = function(u){ var a = Math.abs(u); return 0.0026*Math.exp(-Math.pow((a - 0.28)/0.16, 2)) - 0.0012*Math.exp(-Math.pow(a/0.09, 2)); };
    var upT = function(u){ return lift(u) + gap(u)*0.55 + 0.0082*Math.pow(1 - u*u, 0.55) + bow(u); };
    var upB = function(u){ return lift(u) + gap(u)*0.55 - 0.0006*(1 - u*u); };
    var loT = function(u){ return lift(u) - gap(u)*1.45 - 0.0004*(1 - u*u); };
    var loB = function(u){ return lift(u) - gap(u)*1.45 - 0.0112*Math.pow(1 - u*u, 0.7); };
    var tk = L.thin || 1;
    if(tk < 1){                                                  /* a man's lips: thinner, the same opening */
      var upT0 = upT, loB0 = loB;
      upT = function(u){ return upB(u) + (upT0(u) - upB(u))*tk; };
      loB = function(u){ return loT(u) - (loT(u) - loB0(u))*tk; };
    }
    placeLip(L, L.up, W, upT, upB, function(u){ return 0.0042*(1 - u*u); }, 0.0028);
    placeLip(L, L.lo, W, loT, loB, function(u){ return 0.0058*(1 - u*u); }, 0.0028);
    L.in_.visible = L.teeth.visible = o > 0.05;
    if(o > 0.05){
      placeLip(L, L.in_, W*0.98, upB, loT, function(){ return 0; }, 0.0016);
      var th = Math.min(0.0055, 0.011*o);                    /* the upper teeth, just under the upper lip */
      placeLip(L, L.teeth, W*0.6, function(u){ return upB(u*0.6) + 0.0006; },
               function(u){ return upB(u*0.6) - th*Math.sqrt(Math.max(0, 1 - u*u)); }, function(){ return 0; }, 0.0022);
    }
  }

  function buildSkirt(root, dress, sariHex){
    var SK = {rings:26, seg:48}, len = dress ? 0.56 : 0.88;
    var prof = dress ? [[0.118,0.14],[0.15,0.06],[0.168,-0.02],[0.18,-0.25],[0.2,-0.42]]
                     : [[0.118,0.14],[0.15,0.06],[0.17,-0.02],[0.17,-0.36],[0.19,-0.74]], pts = [];
    for(var i = 0; i <= SK.rings; i++){
      var y = 0.14 - len*i/SK.rings, r = prof[prof.length-1][0];
      for(var k = 0; k < prof.length-1; k++){
        var a = prof[k], b = prof[k+1];
        if(y <= a[1] + 1e-9 && y >= b[1] - 1e-9){ r = a[0] + (b[0] - a[0])*(a[1] - y)/(a[1] - b[1]); break; }
      }
      pts.push(new THREE.Vector2(r, y));
    }
    var g = new THREE.LatheGeometry(pts, SK.seg, Math.PI, Math.PI*2);
    var pos = g.attributes.position, n = pos.count;
    var base = new Float32Array(n*3), cols = new Float32Array(n*3), wt = new Float32Array(n);
    var cS = col(dress ? 0x9C1029 : sariHex || 0xC62845), cD = col(dress ? 0x8A0C22 : sariHex ? 0xB8305A : 0x9C1B36), cG = col(dress ? 0x9C1029 : 0xE8B84A);
    for(var v = 0; v < n; v++){
      var xn = pos.getX(v), y2 = pos.getY(v), zn = pos.getZ(v), x = xn*1.1, z = zn*0.85;
      base[v*3] = x; base[v*3+1] = y2; base[v*3+2] = z;
      wt[v] = 0.5 + 0.5*zn/(Math.sqrt(xn*xn + zn*zn) || 1);
      var c = cS;
      if(z > 0 && Math.abs(x) < 0.075 && Math.floor(v/(SK.rings+1)) % 2 === 0 && y2 < 0.1) c = cD;
      if(y2 < -0.67) c = cG;
      cols[v*3] = c.r; cols[v*3+1] = c.g; cols[v*3+2] = c.b;
    }
    g.setAttribute('color', new THREE.BufferAttribute(cols, 3));
    SK.mesh = mesh(g, new THREE.MeshStandardMaterial({vertexColors:true, roughness:dress ? 0.38 : 0.7, side:THREE.DoubleSide}));
    SK.mesh.frustumCulled = false; SK.base = base; SK.w = wt; SK.pos = pos; root.add(SK.mesh);
    return SK;
  }
  function sstep(a, b, x){ var t = Math.min(1, Math.max(0, (x - a)/(b - a))); return t*t*(3 - 2*t); }
  function legPt(d, th, tk, oz, out){
    var L = 0.36, ay, az;
    if(d <= 0){ ay = -d; az = 0; }
    else if(d <= L){ ay = -d*Math.cos(th); az = -d*Math.sin(th); }
    else { var t2 = th + tk, e = d - L; ay = -L*Math.cos(th) - e*Math.cos(t2); az = -L*Math.sin(th) - e*Math.sin(t2); }
    var a = th*sstep(0, 0.08, d) + tk*sstep(0.3, 0.42, d);
    out.y = ay - oz*Math.sin(a); out.z = az + oz*Math.cos(a);
  }
  var pa = {y:0,z:0}, pb = {y:0,z:0}, qa = {y:0,z:0}, qb = {y:0,z:0};
  function skirt(SK, cur){
    var b = SK.base, p = SK.pos, n = p.count;
    for(var v = 0; v < n; v++){
      var x = b[v*3], d = -b[v*3+1], z = b[v*3+2];
      legPt(d, cur.hipLx, cur.kneeLx, z, pa); legPt(d, cur.hipRx, cur.kneeRx, z, pb);
      legPt(d, cur.hipLx, cur.kneeLx, 0, qa); legPt(d, cur.hipRx, cur.kneeRx, 0, qb);
      var f = qa.z >= qb.z ? pa : pb, k = qa.z >= qb.z ? pb : pa, w = SK.w[v];
      p.setXYZ(v, x, k.y + (f.y - k.y)*w, k.z + (f.z - k.z)*w);
    }
    p.needsUpdate = true; SK.mesh.geometry.computeVertexNormals();
  }

  /* ---------------------------------------------------------------- poses */
  var MOODS = {
    happy:{curve:1,browTilt:0,browY:0.004,eyeOpen:1,mouthOpen:0,headX:0},
    neutral:{curve:0.12,browTilt:0,browY:0,eyeOpen:1,mouthOpen:0,headX:0},
    sad:{curve:-0.85,browTilt:-0.38,browY:0.002,eyeOpen:0.78,mouthOpen:0,headX:0.16},
    surprised:{curve:0.1,browTilt:0,browY:0.022,eyeOpen:1.28,mouthOpen:0.85,headX:-0.05},
    laughing:{curve:1,browTilt:-0.1,browY:0.008,eyeOpen:0.3,mouthOpen:0.5,headX:-0.06},
    sleepy:{curve:0.12,browTilt:-0.15,browY:-0.004,eyeOpen:0.12,mouthOpen:0,headX:0.12},
    worried:{curve:-0.35,browTilt:-0.32,browY:0.006,eyeOpen:1,mouthOpen:0,headX:0.06,fx:['sweat']},
    scared:{curve:-0.45,browTilt:-0.45,browY:0.016,eyeOpen:1.25,mouthOpen:0.35,headX:0.04,fx:['sweat']},
    crying:{curve:-0.9,browTilt:-0.45,browY:0.004,eyeOpen:0.3,mouthOpen:0.25,headX:0.18,fx:['tears']},
    embarrassed:{curve:0.45,browTilt:-0.2,browY:0.004,eyeOpen:0.75,mouthOpen:0,headX:0.14,fx:['blush','sweat']},
    confused:{curve:-0.12,browTilt:0.22,browY:0.008,eyeOpen:1,mouthOpen:0,headX:0,headZ:0.16},
    in_love:{curve:1,browTilt:-0.1,browY:0.01,eyeOpen:0.55,mouthOpen:0,headX:0.04,headZ:-0.08,fx:['blush']},
    thinking:{curve:0,browTilt:0.15,browY:0.006,eyeOpen:0.9,mouthOpen:0,headX:-0.1,headZ:0.1},
    disgusted:{curve:-0.7,browTilt:0.35,browY:-0.008,eyeOpen:0.6,mouthOpen:0.1,headX:0.02,headZ:-0.06},
    excited:{curve:1,browTilt:0,browY:0.02,eyeOpen:1.2,mouthOpen:0.4,headX:-0.04},
    proud:{curve:0.8,browTilt:0.05,browY:0.002,eyeOpen:0.7,mouthOpen:0,headX:-0.12},
    bored:{curve:-0.1,browTilt:-0.05,browY:-0.004,eyeOpen:0.55,mouthOpen:0,headX:0.1},
    angry:{curve:-0.6,browTilt:0.48,browY:-0.012,eyeOpen:0.72,mouthOpen:0,headX:0.04,fx:['anger']}
  };
  var KEYS = ['shLx','shLz','elLx','elLz','shRx','shRz','elRx','elRz','hipLx','kneeLx','hipRx','kneeRx',
              'headX','headY','headZ','bodyY','spineX','spineY','shRy','rootX','rootY','mouthOpen','curve','browTilt','browY','eyeOpen'];

  var REACT = {folded_hands:1, namaste:1, scratch_head:1, forehead_slap:1, jump_joy:1, drag:1, slip_fall:1, faint:1, fall_face:1, get_up:1, freeze:1, shiver:1,
               dizzy:1, hit_head:1, double_take:1, hands_up:1};
  var IDLE_LAYER = {idle:1, talk:1, explain:1, arms_crossed:1, hands_on_hips:1, think:1, phone_call:1, use_phone:1, smoke:1, drink_tea:1, point:1, shrug:1};
  var POSE_KIND = null;                          /* the character being posed (some act a little differently) */
  /* Talking hands: speech comes in gesture phrases (an open palm offered, both hands out, a hand to the chest,
     small beats, a rest), each held for a moment and flowing into the next, never a constant flap.
     g = [shx, shz(out), elx, elz] per arm (right, left); the left arm is mirrored. */
  var GEST = {
    rest:  {R:[-0.2,0.1,-0.6,0], L:[-0.2,0.1,-0.6,0]},
    openR: {R:[-0.55,0.36,-1.35,-0.5], L:[-0.22,0.12,-0.7,0]},
    openL: {R:[-0.22,0.12,-0.7,0], L:[-0.55,0.36,-1.35,-0.5]},
    both:  {R:[-0.55,0.4,-1.25,-0.55], L:[-0.53,0.38,-1.28,-0.52]},
    chest: {R:[-0.42,-0.05,-1.9,0.9], L:[-0.22,0.12,-0.75,0]},
    beatR: {R:[-0.58,0.3,-1.5,-0.3], L:[-0.25,0.14,-0.85,0]},
    palmsUp: {R:[-0.45,0.36,-1.4,-0.7], L:[-0.45,0.36,-1.4,-0.7]}
  };
  var GEST_SEQ = ['openR','beatR','both','chest','openL','beatR','palmsUp','openR','rest','both','beatR','openL'];
  function hash1(n){ var x = Math.sin(n*127.1 + 311.7)*43758.5453; return x - Math.floor(x); }
  function smooth(a, b, x){ x = Math.min(1, Math.max(0, (x - a)/(b - a))); return x*x*(3 - 2*x); }
  var GEST_FORCE = null;                         /* (tests: hold one gesture) */
  function gestureAt(t, i){                      /* the gesture of phrase i */
    if(GEST_FORCE) return GEST[GEST_FORCE];
    var g = GEST[GEST_SEQ[Math.floor(hash1(i)*GEST_SEQ.length)]];
    return g;
  }
  function talkHands(tg, t, mouth, seated, amp){
    var PH = 1.25;                                 /* phrases of ~1.0-1.6 s */
    var i = Math.floor(t/PH), u = t/PH - i;
    var a = gestureAt(t, i), b = gestureAt(t, i + 1), w = smooth(0.62, 1.0, u);
    var beat = Math.min(1, (mouth || 0)*1.6);
    var side = ['R','L'];
    for(var q = 0; q < 2; q++){
      var S = side[q], A = a[S], B = b[S], v = [];
      for(var j = 0; j < 4; j++) v.push(A[j] + (B[j] - A[j])*w);
      var active = v[2] < -1.1 ? 1 : 0;            /* a raised forearm moves with the stresses of the speech */
      v[2] -= active*(0.2*beat + 0.06*Math.sin(t*3.1 + q*1.7));
      v[0] -= active*0.04*beat;
      if(seated && v[2] > -1.0){ v[0] = -0.55; v[2] = -0.5; v[1] = 0.12; }   /* resting hand: on the thigh */
      v[0] *= amp; v[2] = -0.3 + (v[2] + 0.3)*amp;
      if(S === 'R'){ tg.shRx = v[0]; tg.shRz = -v[1]; tg.elRx = v[2]; tg.elRz = v[3]; }
      else { tg.shLx = v[0]; tg.shLz = v[1]; tg.elLx = v[2]; tg.elLz = -v[3]; }
    }
    var lift = (a.R[2] + a.L[2] + b.R[2] + b.L[2]) < -3.4 ? 1 : 0;
    tg.spineX = 0.03*lift + 0.015*Math.sin(t*1.9);    /* leans in a touch while gesturing */
    tg.spineY = 0.05*Math.sin(t*0.8) + 0.04*(gestureAt(t, i) === GEST.openR ? 1 : gestureAt(t, i) === GEST.openL ? -1 : 0)*(1 - w);
  }

  function pose(t, action, mood, mouth, seated){
    var sitUp = action === 'wake_jolt' || action === 'bed_call', bedCall = action === 'bed_call';
    if(action === 'lie_sleep' || action === 'wake_jolt' || action === 'sleep_stand' || bedCall) action = 'sleep';
    var m = MOODS[mood] || MOODS.neutral, tg = {}, s = Math.sin, k;
    for(k = 0; k < KEYS.length; k++) tg[KEYS[k]] = 0;
    tg.shLz = 0.1; tg.shRz = -0.1;
    tg.curve = m.curve; tg.browTilt = m.browTilt; tg.browY = m.browY; tg.eyeOpen = m.eyeOpen;
    tg.mouthOpen = m.mouthOpen; tg.headX = m.headX; tg.headZ = m.headZ || 0;
    if(mood === 'laughing') tg.mouthOpen = 0.35 + 0.3*Math.abs(s(t*11));
    tg.bodyY = s(t*1.6)*0.004;
    tg.headY = s(t*0.5)*0.08;
    tg.shLx = s(t*1.2)*0.03; tg.shRx = -s(t*1.2)*0.03;
    var sitting = action.indexOf('sit') === 0 && action !== 'sit_sleep';

    if(action === 'wave'){
      tg.shRz = -2.5; tg.elRz = -0.5 + s(t*9)*0.45; tg.headZ = -0.08; tg.headY = 0;
    } else if(action === 'walk'){
      var p = t*5;
      tg.hipLx = -s(p)*0.45; tg.hipRx = s(p)*0.45;
      tg.kneeLx = Math.max(0, Math.cos(p))*0.85 + 0.05; tg.kneeRx = Math.max(0, -Math.cos(p))*0.85 + 0.05;
      tg.shLx = s(p)*0.4; tg.shRx = -s(p)*0.4; tg.elLx = -0.35; tg.elRx = -0.35;
      tg.bodyY = Math.abs(s(p))*0.016; tg.spineX = 0.05; tg.headY = 0;
    } else if(action === 'punch'){
      var q = (t*2.4) % 1;
      tg.hipLx = -0.25; tg.kneeLx = 0.3; tg.hipRx = 0.2; tg.kneeRx = 0.25; tg.bodyY = -0.02;
      tg.shLx = -0.7; tg.elLx = -1.9; tg.headY = 0;
      if(q < 0.4){ tg.shRx = -1.5; tg.elRx = -0.05; tg.spineY = 0.35; } else { tg.shRx = -0.7; tg.elRx = -1.9; tg.spineY = -0.1; }
    } else if(action === 'slap'){
      var sl = (t*1.3) % 1;
      tg.shRx = 0; tg.shRz = -1.45; tg.headY = 0;
      if(sl < 0.45){ tg.shRy = -0.5; tg.spineY = -0.3; } else { tg.shRy = 1.9; tg.spineY = 0.4; }
    } else if(action === 'sit' || sitting){
      tg.bodyY = -0.34 + s(t*1.6)*0.003;
      tg.hipLx = -1.5; tg.hipRx = -1.5; tg.kneeLx = 1.5; tg.kneeRx = 1.5;
      tg.shLx = -0.55; tg.shRx = -0.55; tg.elLx = -0.5; tg.elRx = -0.5; tg.shLz = 0.12; tg.shRz = -0.12;
      if(action === 'sit_phone' || action === 'sit_read'){ tg.elLx = tg.elRx = -1.2; tg.headX = 0.25; }
      if(action === 'sit_call'){ tg.shRx = -1.95; tg.shRz = -0.36; tg.elRx = -2.04; tg.elRz = 0.44; tg.headZ = -0.12; }
      if(action === 'sit_tea' || action === 'sit_eat'){ tg.elRx = -1.4 - 0.9*Math.pow(0.5 + 0.5*s(t*1.3), 6); }
      if(action === 'sit_hug'){                      /* an arm around the friend sitting on their right (screen left) */
        tg.shRz = -1.35; tg.shRx = -0.35; tg.elRz = -0.25; tg.elRx = -0.9; tg.spineZ = -0.08; tg.headZ = -0.1;
        tg.shRz += 0.04*s(t*1.1);
      }
      if(action === 'sit_worried'){                  /* elbows on the knees, head in the hands, rocking a little */
        tg.spineX = 0.32; tg.headX = 0.3 + 0.04*s(t*2.2); tg.shLx = tg.shRx = -1.15; tg.elLx = tg.elRx = -2.0;
        tg.shLz = -0.15; tg.shRz = 0.15; tg.headY = 0.05*s(t*0.9);
      }
    } else if(action === 'sleep' || action === 'sit_sleep'){
      tg.bodyY = -0.61; tg.rootX = -Math.PI/2; tg.rootY = 0.9;
      tg.shLx = 0; tg.shRx = 0; tg.shLz = 0.25; tg.shRz = -0.25;
      tg.headX = 0; tg.headY = 0; tg.browTilt = 0; tg.browY = 0; tg.curve = 0.12;
      tg.eyeOpen = 0.05; tg.mouthOpen = 0.1 + 0.08*(s(t*1.4) + 1);
    } else if(action.indexOf('gest_') === 0){
      GEST_FORCE = action.slice(5); talkHands(tg, t, 0, seated, 1); GEST_FORCE = null;
    } else if(action === 'talk'){
      /* talking with the hands: gesture phrases that flow into each other, beats on the stresses, nods */
      var amp = POSE_KIND === 'woman' || POSE_KIND === 'riya' || POSE_KIND === 'aunty' ? 0.85 : 1;
      talkHands(tg, t, mouth, seated, amp);
      tg.headX = m.headX + 0.035*Math.min(1, (mouth || 0)*1.6) + 0.02*s(t*1.3); tg.headY = s(t*0.7)*0.09 + 0.03*s(t*1.9);
      tg.headZ = (m.headZ || 0) + 0.035*s(t*1.1);
      if(POSE_KIND === 'oldman'){                /* an elder explaining: one hand up and wagging, the other resting, slow nods */
        var bo = Math.max(0, s(t*1.9));
        tg.shRx = -0.55 - 0.25*bo; tg.shRz = -0.5 - 0.25*bo; tg.elRx = -1.2 - 0.3*bo + 0.12*s(t*6.5); tg.elRz = 0.35;
        tg.shLx = -0.35; tg.shLz = 0.35; tg.elLx = -1.1 + 0.05*s(t*1.2); tg.elLz = -0.2;
        tg.headX = m.headX + 0.07*s(t*3.2); tg.headY = 0.12*s(t*0.9); tg.headZ = (m.headZ || 0) + 0.05*s(t*1.4);
        tg.spineX = 0.06 + 0.02*s(t*1.6); tg.spineY = 0.08*s(t*0.9);
      }
    } else if(action === 'hair_swipe'){
      /* lost in the song: the right hand slowly running back through the hair, the head tipped back */
      var hs = 0.5 + 0.5*s(t*1.6);
      tg.shRx = -2.7 - 0.15*hs; tg.shRz = -0.9; tg.elRx = -1.3 - 0.3*hs; tg.elRz = 1.2;
      tg.shLx = -0.2; tg.shLz = 0.15; tg.elLx = -0.5;
      tg.headX = (m.headX || 0) - 0.22 - 0.08*hs; tg.headZ = 0.12 + 0.04*s(t*0.8); tg.headY = -0.15;
      tg.spineX = -0.06; tg.spineZ = 0.04*s(t*0.8); tg.rootY = 0.1*s(t*0.7);
    } else if(action === 'croon'){
      /* singing with feeling: the left hand drifting out and back, the head rolling, swaying slowly */
      var cr = s(t*1.3);
      tg.shLx = -0.75 + 0.2*cr; tg.shLz = 0.55 + 0.15*cr; tg.elLx = -0.9 - 0.25*cr; tg.elLz = 0.5;
      tg.shRx = -0.25; tg.shRz = -0.12; tg.elRx = -0.6;
      tg.headX = (m.headX || 0) - 0.16 + 0.06*s(t*1.1); tg.headZ = -0.12*cr; tg.headY = 0.12*s(t*0.6);
      tg.spineZ = 0.06*cr; tg.rootY = -0.12*cr;
    } else if(action === 'point_laugh'){
      /* laughing at a friend on his left: points with the left arm, the right fist on the hip, bouncing */
      var bz = Math.abs(s(t*7));
      tg.shLx = -1.2 + 0.05*bz; tg.shLz = 0.6; tg.elLx = -0.12 + 0.08*s(t*6); tg.elLz = 0;
      tg.shRz = -0.75; tg.shRx = 0.15; tg.elRx = -1.25; tg.elRz = 0.9;
      tg.bodyY = 0.025*bz; tg.spineX = -0.06 + 0.03*bz; tg.headX = (m.headX || 0) - 0.1 + 0.05*bz; tg.headY = 0.35;
    } else if(action === 'chest_laugh'){
      /* hands to the chest, laughing hard: shoulders bouncing, the head thrown back */
      var bc = Math.abs(s(t*8));
      tg.shRx = -0.42; tg.shRz = 0.05; tg.elRx = -1.95; tg.elRz = 0.9;
      tg.shLx = -0.38; tg.shLz = -0.02; tg.elLx = -1.8; tg.elLz = -0.85;
      tg.bodyY = 0.02*bc; tg.spineX = -0.1 + 0.05*bc; tg.headX = (m.headX || 0) - 0.18 + 0.06*bc; tg.headZ = 0.06*s(t*2);
    } else if(action === 'open_sway'){
      /* "arre yaar!": both arms open low, palms up, swinging one up then the other, the body swaying */
      var ps = s(t*3.2), up = Math.max(0, ps), dn = Math.max(0, -ps);
      tg.shRx = -0.35 - 0.25*up; tg.shRz = -0.55 - 0.35*up; tg.elRx = -0.8 - 0.5*up; tg.elRz = -0.6;
      tg.shLx = -0.35 - 0.25*dn; tg.shLz = 0.55 + 0.35*dn; tg.elLx = -0.8 - 0.5*dn; tg.elLz = 0.6;
      tg.rootY = 0.12*ps; tg.spineZ = 0.08*ps; tg.headZ = -0.08*ps; tg.headX = (m.headX || 0) - 0.1;
      tg.bodyY = 0.015*Math.abs(s(t*6.4)); tg.hipLx = 0.12*up; tg.kneeLx = 0.25*up; tg.hipRx = 0.12*dn; tg.kneeRx = 0.25*dn;
    } else if(action === 'wag_finger'){
      /* scolding: the forearm up beside the face, index finger raised and wagging, a stern little head shake */
      var wg = s(t*9);
      tg.shRx = -1.0; tg.shRz = -0.95; tg.elRx = -1.6; tg.elRz = 0.3*wg;
      tg.shLx = 0.05; tg.shLz = 0.12; tg.elLx = -0.15;
      tg.headY = -0.06*wg; tg.headX = (m.headX || 0) - 0.05;
    } else if(action === 'point'){
      tg.shRx = -1.25; tg.shRz = -0.55; tg.elRx = -0.1 + 0.08*s(t*5); tg.headY = 0;
      tg.shLx = -0.35; tg.shLz = 0.18; tg.elLx = -1.3;
    } else if(action === 'cheer' || action === 'jump' || action === 'dance'){
      tg.shLz = 2.6 + 0.15*s(t*7); tg.shRz = -2.6 + 0.15*s(t*7); tg.elLz = 0.3; tg.elRz = -0.3;
      if(action === 'jump') tg.bodyY = Math.abs(s(t*4.5))*0.22;
      if(action === 'dance'){ tg.rootY = 0.35*s(t*3); tg.bodyY = Math.abs(s(t*6))*0.03; tg.hipLx = 0.2*s(t*6); tg.hipRx = -0.2*s(t*6); }
    } else if(action === 'think'){
      tg.shRx = -0.85; tg.shRz = 0.3; tg.elRx = -2.2; tg.headX = 0.06; tg.headZ = 0.08; tg.headY = 0.15;
      tg.shLx = -0.4; tg.elLx = -1.4; tg.elLz = -0.6;
    } else if(REACT[action]){                        /* reactions and slapstick */
      var ez = function(x){ x = Math.min(1, Math.max(0, x)); return x*x*(3 - 2*x); };
      tg.headY = 0;
      if(action === 'folded_hands' || action === 'namaste'){   /* palms pressed together in front of the chest, pleading */
        tg.shLx = tg.shRx = -0.55; tg.shLz = -0.12; tg.shRz = 0.12; tg.elLx = tg.elRx = -1.65; tg.elLz = -0.95; tg.elRz = 0.95;
        tg.headX = (m.headX || 0) + 0.06 + 0.04*s(t*2.4); tg.spineX = 0.05;
        tg.shLx += 0.05*s(t*2.4); tg.shRx += 0.05*s(t*2.4);    /* a small pleading shake of the joined hands */
      } else if(action === 'hands_up'){             /* surrender: both hands up beside the head, palms out, trembling */
        tg.shLz = 1.3; tg.shRz = -1.3; tg.shLx = tg.shRx = -0.2; tg.elLz = 1.95; tg.elRz = -1.95;
        tg.shLz += 0.03*s(t*23); tg.shRz -= 0.03*s(t*21); tg.headX = (m.headX || 0) - 0.05; tg.spineX = -0.04;
      } else if(action === 'scratch_head'){                 /* puzzled: scratching the side of the head */
        tg.shRx = -2.2; tg.shRz = -0.75; tg.elRx = -2.05 + 0.18*s(t*16); tg.elRz = 0.2;
        tg.headZ = 0.14; tg.browTilt = 0.22; tg.curve = -0.15;
      } else if(action === 'forehead_slap'){         /* "oh no!": the palm smacks the forehead, the head knocks back */
        var fq = (t*1.1) % 1, hit = fq > 0.22 ? 1 : fq/0.22;
        tg.shRx = -1.4 - 0.95*hit; tg.shRz = 0.1 + 0.25*hit; tg.elRx = -1.3 - 1.25*hit;
        tg.headX = fq > 0.22 && fq < 0.45 ? -0.2 : -0.05; tg.eyeOpen = 0.15; tg.curve = -0.5;
      } else if(action === 'jump_joy'){              /* jumping for joy, fists in the air, knees tucked */
        var jp = Math.abs(s(t*4.6)); tg.bodyY = jp*0.24;
        tg.shLz = 2.55 + 0.15*s(t*9.2); tg.shRz = -2.55 - 0.15*s(t*9.2); tg.elLz = 0.3; tg.elRz = -0.3;
        tg.hipLx = tg.hipRx = -0.7*jp; tg.kneeLx = tg.kneeRx = 1.2*jp; tg.curve = 1; tg.eyeOpen = 0.35; tg.mouthOpen = 0.55; tg.headX = -0.12;
      } else if(action === 'drag'){                  /* dragging someone by the arm: leaning back, stepping backwards */
        var dp = t*3.2;
        tg.spineX = -0.22; tg.shLx = tg.shRx = -1.35; tg.shLz = -0.1; tg.shRz = 0.1; tg.elLx = tg.elRx = -0.25;
        tg.hipLx = 0.12 + s(dp)*0.22; tg.hipRx = 0.12 - s(dp)*0.22; tg.kneeLx = 0.12 + Math.max(0, s(dp))*0.25; tg.kneeRx = 0.12 + Math.max(0, -s(dp))*0.25;
        tg.bodyY = -0.03; tg.headX = 0.05; tg.curve = -0.4; tg.browTilt = 0.3; tg.eyeOpen = 0.6;
      } else if(action === 'slip_fall' || action === 'faint'){   /* flat on the back (feet up first when slipping) */
        var d0 = action === 'faint' ? 0.35 : 0, sf = ez((t - d0)/(action === 'faint' ? 0.55 : 0.35));
        tg.rootX = -Math.PI/2*sf; tg.bodyY = -0.62*sf;
        tg.hipLx = -1.4*Math.sin(Math.PI*Math.min(1, sf*1.2))*(action === 'faint' ? 0 : 1) - (sf >= 1 ? 0.25 : 0); tg.hipRx = tg.hipLx*0.8;
        tg.shLz = 0.3 + 1.2*Math.sin(Math.PI*sf); tg.shRz = -tg.shLz;
        tg.eyeOpen = sf >= 1 ? (action === 'faint' ? 0.02 : 0.3) : 1.3; tg.mouthOpen = sf >= 1 ? 0.15 : 0.6; tg.curve = -0.4;
        if(sf >= 1 && action === 'slip_fall'){ tg.headX = 0.1*s(t*3); tg.hipLx = -0.3; tg.hipRx = -0.1; tg.kneeLx = 0.4; }
      } else if(action === 'fall_face'){             /* tripped: flat on the face, arms out in front */
        var ff = ez(t/0.4);
        tg.rootX = Math.PI/2*ff; tg.bodyY = -0.64*ff; tg.shLx = tg.shRx = -2.9*ff; tg.shLz = 0.35; tg.shRz = -0.35;
        tg.hipLx = 0.15*ff; tg.kneeLx = 0.5*ff; tg.headX = -0.4*ff; tg.eyeOpen = 0.2; tg.mouthOpen = 0.3; tg.curve = -0.6;
      } else if(action === 'get_up'){                /* from flat on the back up to standing, dusting off */
        var gu = ez(t/1.1);
        tg.rootX = -Math.PI/2*(1 - gu); tg.bodyY = -0.62*(1 - gu); tg.hipLx = tg.hipRx = -1.2*Math.sin(Math.PI*gu); tg.kneeLx = tg.kneeRx = 1.3*Math.sin(Math.PI*gu);
        tg.shLz = 0.4; tg.shRz = -0.4; tg.eyeOpen = 0.7; tg.curve = -0.3;
        if(gu >= 1){ tg.shRx = -0.6; tg.elRx = -1.0 + 0.3*s(t*12); }
      } else if(action === 'freeze' || action === 'shiver'){   /* stiff with shock / hugging themselves, trembling */
        tg.rootZ = 0.012*s(t*55); tg.eyeOpen = 1.3; tg.browTilt = -0.4; tg.browY = 0.014;
        if(action === 'freeze'){ tg.shLz = 0.06; tg.shRz = -0.06; tg.mouthOpen = 0.45; tg.curve = -0.2; }
        else { tg.shLx = tg.shRx = -1.0; tg.shLz = -0.55; tg.shRz = 0.55; tg.elLx = tg.elRx = -1.6; tg.elLz = 0.5; tg.elRz = -0.5; tg.curve = -0.6; tg.headX = 0.1; }
      } else if(action === 'dizzy' || action === 'hit_head'){  /* wobbling, the head circling (hands on the head when bonked) */
        tg.rootZ = 0.1*s(t*3); tg.spineZ = -0.06*s(t*3); tg.headZ = 0.15*s(t*3 + 1); tg.headX = 0.08*Math.cos(t*3 + 1);
        tg.eyeOpen = 0.45; tg.curve = -0.2; tg.mouthOpen = 0.2;
        if(action === 'hit_head'){ tg.shLx = tg.shRx = -2.5; tg.shLz = 0.55; tg.shRz = -0.55; tg.elLx = tg.elRx = -1.7; tg.eyeOpen = 0.12; }
        else { tg.shLz = 0.7; tg.shRz = -0.7; }
      } else if(action === 'double_take'){           /* glances away, then snaps back, shocked */
        var back = t > 0.55;
        tg.headY = back ? 0 : 0.85; tg.eyeOpen = back ? 1.35 : 1; tg.mouthOpen = back ? 0.5 : 0; tg.browY = back ? 0.02 : 0;
        tg.bodyY = back && t < 0.7 ? 0.03 : 0; tg.shLz = back ? 0.45 : 0.1; tg.shRz = back ? -0.45 : -0.1;
      }
    } else if(action === 'facepalm'){
      tg.shRx = -1.3; tg.shRz = 0.35; tg.elRx = -2.3; tg.headX = 0.18; tg.headY = 0;
    } else if(action === 'explain'){
      /* explaining: more of both hands out and palms up, a slower rhythm */
      talkHands(tg, t*0.85 + 3.7, mouth, seated, 1.05);
      tg.headX = m.headX + 0.04*Math.min(1, (mouth || 0)*1.6); tg.headY = s(t*0.6)*0.1; tg.headZ = (m.headZ || 0) + 0.04*s(t*0.9);
    } else if(action === 'clap'){
      var c = 0.15*Math.abs(s(t*9));
      tg.shLx = tg.shRx = -1.15; tg.shLz = -0.3 + c; tg.shRz = 0.3 - c; tg.elLx = tg.elRx = -0.5;
    } else if(action === 'shrug'){
      tg.shLz = 0.55; tg.shRz = -0.55; tg.elLx = tg.elRx = -1.5; tg.headZ = 0.12*s(t*3);
    } else if(action === 'arms_crossed' || action === 'turn_away'){
      tg.shLx = tg.shRx = -0.55; tg.elLx = tg.elRx = -1.8; tg.elLz = -1.1; tg.elRz = 1.1;
    } else if(action === 'stop'){
      tg.shRx = -1.45; tg.shRz = -0.15; tg.elRx = -1.25;
    } else if(action === 'thumbs_up' || action === 'ok_sign'){
      tg.shRx = -0.9; tg.elRx = -1.3; tg.shRz = -0.2;
    } else if(action === 'wipe_tears'){
      tg.shRx = -1.3; tg.shRz = 0.35; tg.elRx = -2.3 + 0.12*s(t*9); tg.headX = 0.15;
    } else if(action === 'hold_parcel'){
      tg.shLx = tg.shRx = -0.6; tg.elLx = tg.elRx = -1.0; tg.shLz = -0.15; tg.shRz = 0.15;
    } else if(action === 'hide_behind'){
      tg.shLx = tg.shRx = 0.55; tg.elLx = tg.elRx = -0.4; tg.shLz = 0.05; tg.shRz = -0.05; tg.headY = 0.2*s(t*3);
    } else if(action === 'throw'){
      if(t < 0.5){ tg.shRz = -2.6; tg.elRz = -0.8; tg.spineY = 0.3; } else { tg.shRx = -1.4; tg.shRz = -0.2; tg.spineY = -0.3; }
    } else if(action === 'look_around'){
      tg.headY = 0.55*s(t*1.6);
    } else if(action === 'idle' && mood === 'laughing'){
      /* a big laugh: head thrown back, shoulders shaking, hands on the belly, bouncing */
      var lb = Math.abs(s(t*12));
      tg.headX = -0.28 + 0.07*lb; tg.spineX = -0.06 + 0.06*lb; tg.bodyY = -0.012*lb;
      tg.shLx = tg.shRx = -0.35; tg.elLx = tg.elRx = -1.25; tg.shLz = 0.1; tg.shRz = -0.1;
      tg.elLz = -0.5; tg.elRz = 0.5;
      tg.headZ = 0.06*s(t*3); tg.mouthOpen = 0.7 + 0.3*lb; tg.eyeOpen = 0.25;
    } else if(action === 'side_hug' || action === 'side_hug_r'){
      /* an arm round the friend beside them (on their left; _r: on their right), leaning in, a little sway */
      var sw2 = 0.04*s(t*1.6);
      if(action === 'side_hug'){ tg.shLx = HUGA[0]; tg.shLz = HUGA[1]; tg.elLx = HUGA[2]; tg.elLz = HUGA[3]; tg.spineZ = 0.08 + sw2; tg.headZ = 0.12; }
      else { tg.shRx = HUGA[0]; tg.shRz = -HUGA[1]; tg.elRx = HUGA[2]; tg.elRz = -HUGA[3]; tg.spineZ = -0.08 - sw2; tg.headZ = -0.12; }
    } else if(action === 'hand_on_shoulder'){
      /* a friendly hand out on someone's shoulder beside them, leaning in a little */
      tg.shRx = -0.85; tg.shRz = -0.35; tg.elRx = -0.35; tg.spineX = 0.08; tg.headX = 0.1;
      tg.shRx += 0.06*s(t*5)*Math.max(0, s(t*1.3));                 /* a couple of pats */
    } else if(action === 'squat' || action === 'squat_call' || action === 'warm_hands'){
      /* squatting on the ground: hips low, knees up, forearms resting on the knees, leaning forward */
      tg.bodyY = -0.53 + s(t*1.6)*0.003;
      tg.hipLx = tg.hipRx = -2.0; tg.kneeLx = tg.kneeRx = 2.3; tg.spineX = 0.35; tg.headX = -0.2;
      tg.shLx = tg.shRx = -0.75; tg.elLx = tg.elRx = -0.55; tg.shLz = 0.25; tg.shRz = -0.25;
      if(action === 'squat_call'){ tg.shRx = -1.95; tg.shRz = -0.36; tg.elRx = -2.04; tg.elRz = 0.44; tg.headZ = -0.12; }
      if(action === 'warm_hands'){ tg.shLx = tg.shRx = -1.1; tg.elLx = tg.elRx = -0.6 + 0.08*s(t*3); }
    } else if(action === 'handcuffed'){
      /* wrists cuffed together in front, shoulders slumped, head hanging */
      tg.shLx = tg.shRx = -0.45; tg.shLz = -0.65; tg.shRz = 0.65; tg.elLx = tg.elRx = -0.6; tg.elLz = 0.2; tg.elRz = -0.2;
      tg.spineX = 0.1; tg.headX = (m.headX || 0) + 0.15 + 0.03*s(t*1.3); tg.headY = 0.08*s(t*0.6);
    } else if(action === 'hands_on_hips'){
      /* fists on the hips, elbows out: a stern aunty keeping watch */
      tg.shLz = 0.75; tg.shRz = -0.75; tg.shLx = tg.shRx = 0.15; tg.elLx = tg.elRx = -1.25; tg.elLz = -0.9; tg.elRz = 0.9;
      tg.headY = 0.25*s(t*0.7); tg.headX = (m.headX || 0) - 0.04;
    } else if(action === 'smoke' || action === 'walk_smoke'){
      /* the cigarette goes to the lips now and then, between puffs it is held low */
      var dr = Math.pow(0.5 + 0.5*s(t*1.2), 8);
      tg.shRx = -0.35 - 0.25*dr; tg.shRz = -0.12 + 0.1*dr; tg.elRx = -1.3 - 1.0*dr; tg.elRz = 0.25*dr;
      if(action === 'walk_smoke'){ var pw = t*5;
        tg.hipLx = -s(pw)*0.45; tg.hipRx = s(pw)*0.45;
        tg.kneeLx = Math.max(0, Math.cos(pw))*0.85 + 0.05; tg.kneeRx = Math.max(0, -Math.cos(pw))*0.85 + 0.05;
        tg.shLx = s(pw)*0.4; tg.elLx = -0.35; tg.bodyY = Math.abs(s(pw))*0.016; }
    } else if(action === 'phone_call'){
      /* phone pressed to the ear (same arm as the seated call), the free hand loose at the side */
      tg.shRx = -1.95; tg.shRz = -0.36; tg.elRx = -2.04; tg.elRz = 0.44; tg.headZ = -0.12;
      tg.shLx = -0.15 + 0.05*s(t*0.8); tg.shLz = 0.12; tg.elLx = -0.35;
    } else if(action === 'use_phone'){
      /* the phone held up in front of the chest in both hands, head bowed to the screen, the thumb scrolling now and then */
      var sc = Math.pow(0.5 + 0.5*s(t*2.3), 6);
      tg.shRx = -1.3; tg.shRz = 0.22; tg.elRx = -1.4 - 0.06*sc; tg.elRz = 0.62;
      tg.shLx = -1.27; tg.shLz = -0.2; tg.elLx = -1.35; tg.elLz = -0.62;
      tg.headX = 0.22 + 0.02*s(t*0.6); tg.headY = 0.04*s(t*0.5); tg.spineX = 0.03;
    } else if(action === 'read_book'){
      tg.shLx = tg.shRx = -0.45; tg.elLx = tg.elRx = -1.35; tg.headX = 0.25; tg.headY = 0;
    } else if(action === 'drink_tea' || action === 'eat'){
      tg.shRx = -0.45; tg.elRx = -1.4 - 0.9*Math.pow(0.5 + 0.5*s(t*1.3), 6);
    }
    if(sitUp){                                   /* woken with a jolt: sits bolt upright, legs still under the covers */
      var j = Math.min(1, t*5);
      tg.rootX = -Math.PI/2*(1 - j); tg.rootY = 0.9; tg.bodyY = -0.61 + 0.27*j;
      tg.hipLx = tg.hipRx = -1.5*j; tg.kneeLx = tg.kneeRx = 0;
      tg.shLz = 0.5; tg.shRz = -0.5; tg.elLx = tg.elRx = -0.4; tg.shLx = tg.shRx = -0.2;
      tg.headX = -0.05; tg.headY = 0; tg.curve = m.curve; tg.browTilt = m.browTilt; tg.browY = m.browY;
      tg.eyeOpen = Math.max(1.1, m.eyeOpen); tg.mouthOpen = Math.max(0.3, m.mouthOpen); tg.sitUp = j;
      if(bedCall){                               /* propped up on the pillow, chatting on the phone for hours */
        j = 0.72; tg.sitUp = j; tg.rootY = 0.1; tg.rootX = -Math.PI/2*(1 - j); tg.bodyY = -0.61 + 0.27*j; tg.hipLx = tg.hipRx = -1.5*j;
        tg.shRx = -1.95; tg.shRz = -0.36; tg.elRx = -2.04; tg.elRz = 0.44;
        tg.shLx = -0.3; tg.shLz = 0.35; tg.elLx = -0.9 + 0.15*s(t*0.8);
        tg.headX = 0.12; tg.headZ = -0.15 + 0.05*s(t*0.7); tg.headY = 0.1*s(t*0.4);
        tg.eyeOpen = m.eyeOpen; tg.mouthOpen = m.mouthOpen;
        if(mood === 'laughing') tg.mouthOpen = 0.35 + 0.3*Math.abs(s(t*11));
      }
    }
    if(seated && !sitting && action !== 'sleep' && action !== 'sit_sleep'){   /* on the sofa: legs seated, the rest acts */
      tg.bodyY = -0.34 + s(t*1.6)*0.003; tg.rootX = 0;
      tg.hipLx = -1.5; tg.hipRx = -1.5; tg.kneeLx = 1.5; tg.kneeRx = 1.5;
      if(action === 'idle'){ tg.shLx = tg.shRx = -0.55; tg.elLx = tg.elRx = -0.5; tg.shLz = 0.12; tg.shRz = -0.12; }
    }
    if(V2[POSE_KIND] && !seated && !sitting && action !== 'sleep' && action !== 'sit_sleep' && !sitUp){
      tg.breath = s(t*1.7);                          /* breathing, and the shoulders rising a touch with it */
      tg.shLz += 0.012*tg.breath; tg.shRz -= 0.012*tg.breath;
      if(action === 'walk' || action === 'walk_smoke'){   /* hips sway, shoulders counter-turn, the body bobs twice a stride */
        var pv = t*5;
        tg.rootZ = 0.035*s(pv); tg.spineZ = -0.02*s(pv); tg.spineY = -0.13*s(pv); tg.headY = 0.11*s(pv);
        tg.bodyY = 0.02*Math.abs(Math.cos(pv)); tg.spineX = 0.06;
        tg.kneeLx = Math.max(0, Math.cos(pv))*0.95 + 0.08; tg.kneeRx = Math.max(0, -Math.cos(pv))*0.95 + 0.08;
        tg.shLx = s(pv)*0.5; tg.elLx = -0.25 - 0.35*Math.max(0, -s(pv));
        if(action === 'walk'){ tg.shRx = -s(pv)*0.5; tg.elRx = -0.25 - 0.35*Math.max(0, s(pv)); }
      } else if(IDLE_LAYER[action]){                 /* standing: weight shifting from leg to leg, the head tilting slowly */
        var wv = s(t*0.45);
        tg.rootZ = 0.018*wv; tg.spineZ = -0.024*wv;
        tg.kneeLx = (tg.kneeLx || 0) + 0.07*Math.max(0, wv); tg.kneeRx = (tg.kneeRx || 0) + 0.07*Math.max(0, -wv);
        tg.headZ += 0.035*s(t*0.37 + 1); tg.headX += 0.02*s(t*0.29 + 2);
      }
    }
    var bigLaugh = action === 'idle' && mood === 'laughing';
    if(mouth != null && !bigLaugh && (action !== 'sleep' || sitUp) && action !== 'sit_sleep') tg.mouthOpen = Math.max(mood === 'surprised' ? 0.3 : 0, mouth);
    return tg;
  }

  function apply(rig, cur, blinkMul, rotY){
    var J = rig.J;
    J.armL.sh.rotation.set(cur.shLx, 0, cur.shLz); J.armL.el.rotation.set(cur.elLx, 0, cur.elLz);
    J.armR.sh.rotation.set(cur.shRx, cur.shRy, cur.shRz); J.armR.el.rotation.set(cur.elRx, 0, cur.elRz);
    J.legL.hip.rotation.x = cur.hipLx; J.legL.knee.rotation.x = cur.kneeLx; J.legL.hip.rotation.z = cur.hipLz || 0;
    J.legR.hip.rotation.x = cur.hipRx; J.legR.knee.rotation.x = cur.kneeRx; J.legR.hip.rotation.z = cur.hipRz || 0;
    J.head.rotation.set(cur.headX + rig.headBias, cur.headY, cur.headZ);
    J.spine.rotation.set(cur.spineX + rig.spineBias, cur.spineY, cur.spineZ || 0);
    rig.root.rotation.set(cur.rootX, cur.rootY + rotY, cur.rootZ || 0);
    rig.root.position.y = 0.80 + cur.bodyY;
    if(rig.SK) skirt(rig.SK, cur);
    if(rig.v2){
      var eo = cur.eyeOpen*blinkMul;
      rig.eyes.forEach(function(e){ e.scale.y = Math.max(1, Math.min(1.25, cur.eyeOpen)); });
      (rig.lids || []).forEach(function(l){ l.rotation.x = eo >= 1 ? -0.85 - 0.5*(eo - 1) : -0.85 + (1 - Math.max(0, eo))*(Math.PI/2 + 0.85); });
      var tt = rig.t || 0, gx = Math.sin(tt*0.61 + 0.7) > 0.8 ? 0.0055 : (Math.sin(tt*0.47 + 2.1) > 0.85 ? -0.0055 : 0);
      (rig.irises || []).forEach(function(arr){ arr.forEach(function(q){ q.m.position.x = q.x + gx; }); });
      var smile = Math.max(0, cur.curve);
      var cs = Math.max(0, (cur.curve - 0.5)*2);
      if(rig.cheeks) rig.cheeks.forEach(function(c){ c.m.visible = cs > 0; c.m.position.y = c.y + 0.008*cs; c.m.position.z = c.z + 0.0075*cs; });
      var mo = cur.mouthOpen, L2 = rig.lipR;
      if(rig.tongue) rig.tongue.visible = mo > 0.3 && !!L2;
      if(rig.tongue && L2 && mo > 0.3){ var ty = L2.y0 - 0.017*mo*1.15; rig.tongue.position.set(0, ty, L2.faceZ(0, ty) + 0.0019); }
      J.root = rig.root;
      rig.root.rotation.z = cur.rootZ || 0; J.spine.rotation.z = cur.spineZ || 0;
      if(rig.chest){ var br = cur.breath || 0; rig.chest.scale.set(1.2*(1 + 0.012*br), 1 + 0.006*br, rig.chestZ*(1 + 0.02*br)); }
    } else
    rig.eyes.forEach(function(e){ e.scale.y = Math.max(0.05, cur.eyeOpen*blinkMul); });
    rig.brows.forEach(function(b){
      b.rotation.z = (cur.browTilt + rig.browBias)*b.userData.side;
      b.position.y = b.userData.y + cur.browY;
    });
    var c = cur.curve*0.6;
    if(Math.abs(c) < 0.06) c = c < 0 ? -0.06 : 0.06;
    rig.arcWrap.scale.y = c;
    var o = cur.mouthOpen;
    rig.open.visible = o > 0.04;
    rig.open.scale.set(0.9 + o*0.25, Math.max(0.05, o*0.85), 0.3);
    if(rig.lipR){ rig.open.visible = false; rig.arcWrap.visible = false; shapeLips(rig.lipR, cur.curve, o, rig.v2 ? rig.vowel : 0); }
    if(rig.dz){
      rig.open.visible = false; rig.arcWrap.visible = false;
      var hx = ChintuDesign.face(rig.dz, rig.mood, cur, blinkMul, rig.t || 0);
      J.head.rotation.x += hx.hp*0.5; J.head.rotation.z += hx.hr*0.5;
    }
    if(rig.neck){                                     /* the neck follows part of the head's turn and nod */
      rig.neck.rotation.set(J.head.rotation.x*0.45, J.head.rotation.y*0.5, J.head.rotation.z*0.45);
    }
    if(J.armR.hand){                                  /* jointed fingers for everyone */
      var act = rig.action || 'idle', hp = 'relax';
      if(PROP_FOR[act] || (rig.held && HELD3D[rig.held] && !PROP_FOR[act])) hp = 'grip';
      else if(act === 'wave' || act === 'cheer' || act === 'shrug' || act === 'talk' || act === 'explain') hp = 'open';
      else if(act === 'point' || act === 'wag_finger') hp = 'point';
      else if(act === 'thumbs_up') hp = 'thumb';
      else if(act === 'clap' || act === 'facepalm' || act === 'namaste' || act === 'folded_hands') hp = 'flat';
      else if(act === 'forehead_slap' || act === 'hit_head' || act === 'hands_up') hp = 'flat';
      else if(act === 'drag') hp = 'grip';
      else if(act === 'jump_joy' || act === 'shiver') hp = 'fist';
      else if(act === 'scratch_head') hp = 'cup';
      else if(rig.mood === 'angry') hp = 'fist';
      ChintuDesign.handPose(J.armR.hand, hp, rig.t || 0);
      ChintuDesign.handPose(J.armL.hand, PROP_FOR[act] || act === 'point' || act === 'thumbs_up' ? (rig.mood === 'angry' ? 'fist' : 'relax') : hp, rig.t || 0);
    }
  }

  var HUGA = [-0.1, 1.85, 1.3, -0.35];
  var MICX = [-1.62, 0.12, -0.45, 0.0], MIC_TILT = -1.1;
  var CALLS = {phone_call:1, squat_call:1, bed_call:1, sit_call:1};
  var PROP_FOR = {handcuffed:'cuffs', smoke:'cig', walk_smoke:'cig', use_phone:'phone', phone_call:'phone', squat_call:'phone', bed_call:'phone', sit_call:'phone', sit_phone:'phone', drink_tea:'cup', sit_tea:'cup',
                  read_book:'book', sit_read:'book', eat:'snack', sit_eat:'snack'};
  var HELD3D = {garbage_bag:'gbag', bag:'gbag', thaila:'jhola', jhola:'jhola', stool:'dabba', on_stool:'dabba', mic:'mic', mic_out:'mic', flowers:'rose', rose:'rose', sabzi_bag:'jhola', tomato:'tomato', torch:'torch', tiffin:'tiffin', phone:'phone', cup:'cup', book:'book'};
  function effects(rig, action, m, t){
    var want = PROP_FOR[action];
    if(!want && rig.held && HELD3D[rig.held] && !CALLS[action]) want = HELD3D[rig.held];   /* something carried from a line on */
    for(var k in rig.props) rig.props[k].visible = (k === want);
    if(rig.jholaL) rig.jholaL.visible = want === 'jhola';
    if(rig.toolL) rig.toolL.visible = want === 'dabba' && /stool/.test(rig.held || '');
    if(want === 'jhola'){                             /* the thailas hang straight down, whatever the arm does */
      rig.root.updateMatrixWorld(true);
      var upq = rig.root.getWorldQuaternion(new THREE.Quaternion());
      [[rig.props.jhola, rig.J.armR.el], [rig.jholaL, rig.J.armL.el]].forEach(function(q){
        var pq = q[1].getWorldQuaternion(new THREE.Quaternion()).invert();
        q[0].quaternion.copy(pq.multiply(upq)); });
    }
    if(rig.props.mic){ rig.props.mic.rotation.set(rig.held === 'mic_out' ? MIC_TILT : 0, 0, 0); }
    if(rig.props.rose){ rig.props.rose.rotation.set(/^(flowers|rose)$/.test(rig.held || '') ? -1.25 : 0, 0, 0); }
    var php = rig.props.phone;
    php.position.set(0, (rig.handY || -0.275) - 0.03, 0.06); php.rotation.set(action === 'sit_phone' ? Math.PI/2 : 0, 0, 0);
    if(action === 'use_phone'){
      /* cradled in both palms in front of the chest, the screen turned up to his eyes (and a little to us) */
      rig.root.updateMatrixWorld(true);
      var hy = (rig.handY || -0.275) + 0.01, V = THREE.Vector3;
      var hR = rig.J.armR.el.localToWorld(new V(0, hy, 0.03)), hL = rig.J.armL.el.localToWorld(new V(0, hy, 0.03));
      var rq = rig.root.getWorldQuaternion(new THREE.Quaternion());
      var fwd = new V(0, 0, 1).applyQuaternion(rq), up = new V(0, 1, 0);
      var mid = hR.clone().add(hL).multiplyScalar(0.5).addScaledVector(fwd, 0.025).addScaledVector(up, 0.045);
      var eyes = rig.J.head.getWorldPosition(new V()).addScaledVector(fwd, 0.1);   /* his eyes, a little in front of the head's pivot */
      var n = eyes.sub(mid).normalize();                                             /* the screen faces straight at them */
      var yAx = fwd.clone().addScaledVector(n, -fwd.dot(n)).normalize(), xAx = new V().crossVectors(yAx, n);
      var wq = new THREE.Quaternion().setFromRotationMatrix(new THREE.Matrix4().makeBasis(xAx, yAx, n));
      var pq = rig.J.armR.el.getWorldQuaternion(new THREE.Quaternion());
      php.quaternion.copy(pq.invert().multiply(wq));
      php.position.copy(rig.J.armR.el.worldToLocal(mid));
    }
    if(rig.fx.blackEye) rig.fx.blackEye.visible = action === 'handcuffed';
    if(rig.cctv){ rig.cctv.rotation.y = 0.55*Math.sin(t*0.9); rig.cctvLed.visible = Math.floor(t*2) % 2 === 0; }
    if(rig.props.cig && rig.props.cig.visible){             /* smoke curling up from the tip */
      rig.props.cig.userData.smoke.forEach(function(pf){
        var u = (t*0.55 + pf.userData.i/5) % 1;
        pf.position.set(-0.045 + 0.03*Math.sin(u*7 + pf.userData.i), 0.02 + 0.32*u, 0.01*Math.cos(u*5));
        pf.scale.setScalar(0.6 + 2.0*u); pf.material.opacity = 0.85*(1 - u);
      });
    }
    var call = CALLS[action] && rig.earPhone;
    if(rig.earPhone) rig.earPhone.visible = !!call;
    if(call){
      rig.props.phone.visible = false;
      rig.root.updateMatrixWorld(true);
      var hw = rig.J.armR.el.localToWorld(new THREE.Vector3(0, (rig.handY || -0.275), 0.02));
      var hl = rig.J.head.worldToLocal(hw);
      var ep = rig.earPhone;
      ep.position.set(hl.x*0.92, hl.y - 0.06, hl.z + 0.05);
      ep.rotation.set(0.25, -1.25, -0.25);
    }
    var on = {}; (m.fx || []).forEach(function(f){ on[f] = true; });
    var F = rig.fx;
    F.tears.forEach(function(d){
      d.visible = !!on.tears;
      if(!d.visible) return;
      var u = (t*0.9 + d.userData.i*0.5 + (d.userData.side > 0 ? 0.25 : 0)) % 1;
      var x = d.userData.side*(F.eyeX + 0.004 + 0.012*u), y = F.eyeY - 0.03 - 0.13*u;
      d.position.set(x, y, F.faceZ(x, y) + 0.008);
      d.material.opacity = 0.9*(1 - u*u);
    });
    F.sweat.visible = !!on.sweat; F.sweat.position.y = 0.1 - 0.012*((t*0.7) % 1);
    F.anger.visible = !!on.anger; F.anger.scale.setScalar(1 + 0.15*Math.sin(t*12));
    F.blush.forEach(function(b){ b.visible = !!on.blush; });
  }


  /* ---------------------------------------------------------------- characters from a .glb file
     A Ready Player Me style avatar (bones Hips, Spine, Spine1, Spine2, Neck, Head, LeftShoulder, LeftArm, LeftForeArm,
     LeftHand, LeftUpLeg, LeftLeg, LeftFoot and the Right ones; shape keys mouthOpen and mouthSmile). Python loads the
     file once with R3.loadGLB(name, base64); the same poses as the built characters then drive its bones. Each bone is
     turned in world space from a reference pose (standing, arms hanging at the sides), so the file's own bone axes and
     its T-pose do not matter. */
  var GLB = {};
  var BONES = ['Hips','Spine','Spine1','Spine2','Neck','Head','LeftShoulder','LeftArm','LeftForeArm','LeftHand',
               'RightShoulder','RightArm','RightForeArm','RightHand','LeftUpLeg','LeftLeg','LeftFoot',
               'RightUpLeg','RightLeg','RightFoot'];
  function b64buf(b64){
    var bin = atob(b64), u = new Uint8Array(bin.length);
    for(var i = 0; i < bin.length; i++) u[i] = bin.charCodeAt(i);
    return u.buffer;
  }
  function loadGLB(name, b64, height){
    if(!renderer) init();
    if(GLB[name]) return Promise.resolve(true);
    return new Promise(function(res, rej){
      new THREE.GLTFLoader().parse(b64buf(b64), '', function(gltf){
        var model = gltf.scene, B = {}, morph = [];
        model.updateMatrixWorld(true);
        var box = new THREE.Box3().setFromObject(model), h = box.max.y - box.min.y;
        var sc = (height || 1.68)/h;
        model.scale.setScalar(sc);
        model.position.y = -box.min.y*sc;
        var pivot = new THREE.Group(), inner = new THREE.Group();
        inner.add(model); pivot.add(inner); scene.add(pivot);
        model.traverse(function(n){
          if(n.isMesh){
            n.castShadow = true; n.frustumCulled = false;
            if(n.material){ n.material.metalness = 0; if(n.material.map) n.material.map.encoding = THREE.sRGBEncoding; }
            if(n.morphTargetDictionary) morph.push(n);
            if(n.material && name.indexOf('@') > 0 && /^Top/.test(n.material.name)){   /* another outfit colour */
              n.material = n.material.clone();
              var oc = new THREE.Color(parseInt(name.split('@')[1], 16)).convertSRGBToLinear();
              n.material.color.copy(oc).multiplyScalar(/Dark/.test(n.material.name) ? 0.78 : 1);
            }
          }
          if(n.isBone && BONES.indexOf(n.name) >= 0 && !B[n.name]) B[n.name] = n;
        });
        pivot.updateMatrixWorld(true);
        var bind = {}, rest = {};
        BONES.forEach(function(k){ if(B[k]){ bind[k] = B[k].getWorldQuaternion(new THREE.Quaternion()); rest[k] = B[k].quaternion.clone(); } });
        var hip = B.Hips ? B.Hips.getWorldPosition(new THREE.Vector3()).y : 0.9;
        inner.position.y = -hip;                       /* the pivot sits at the hips, like the built characters' root */
        // reference pose: the T-pose's arms brought down to the sides (palms in)
        // measured from the file: each arm bone's own direction, so T-pose and A-pose files both work
        var down = {}, DOWN = new THREE.Vector3(0, -1, 0);
        [['Left', 'L'], ['Right', 'R']].forEach(function(s){
          [['Arm', 'ForeArm'], ['ForeArm', 'Hand'], ['Hand', 'HandMiddle1']].forEach(function(pr){
            var a = B[s[0] + pr[0]], b = model.getObjectByName(s[0] + pr[1]);
            if(!a || !b){ down[s[1] + pr[0]] = new THREE.Quaternion(); return; }
            var d = b.getWorldPosition(new THREE.Vector3()).sub(a.getWorldPosition(new THREE.Vector3())).normalize();
            down[s[1] + pr[0]] = new THREE.Quaternion().setFromUnitVectors(d, DOWN);
          });
        });
        var P = {};
        P.phone = mesh(new THREE.BoxGeometry(0.075, 0.15, 0.012), mat(0x2e323e, 0.3));
        var scr = new THREE.Mesh(new THREE.PlaneGeometry(0.068, 0.14), new THREE.MeshBasicMaterial({color:col(0x7fc8f5)}));
        scr.position.z = 0.0065; P.phone.add(scr);
        P.cup = new THREE.Group();
        P.cup.add(mesh(new THREE.CylinderGeometry(0.032, 0.026, 0.07, 20), mat(0xf4f1ea, 0.4)));
        P.book = new THREE.Group();
        P.book.add(mesh(new THREE.BoxGeometry(0.17, 0.22, 0.025), mat(0xc0392b, 0.6)));
        P.snack = mesh(new THREE.SphereGeometry(0.035, 16, 12), mat(0xe8b54a, 0.6));
        for(var pk in P){ P[pk].visible = false; pivot.add(P[pk]); }
        GLB[name] = {pivot:pivot, inner:inner, B:B, bind:bind, rest:rest, hip:hip, down:down, morph:morph, props:P};
        res(true);
      }, function(e){ rej(String(e && e.message || e)); });
    });
  }
  var _q = new THREE.Quaternion(), _p = new THREE.Quaternion();
  function E(x, y, z){ return new THREE.Quaternion().setFromEuler(new THREE.Euler(x, y, z, 'XYZ')); }
  function turn(G, name, delta){                    /* give bone `name` the world rotation delta * (its bind rotation) */
    var b = G.B[name]; if(!b) return;
    b.parent.updateWorldMatrix(true, false);
    b.parent.getWorldQuaternion(_p);
    b.quaternion.copy(_p.invert()).multiply(_q.copy(delta).multiply(G.bind[name]));
  }
  function applyGLB(G, cur, rotY, action, t, blinkMul, vowel){
    var pv = G.pivot;
    pv.rotation.set(0, 0, 0); pv.position.set(0, 0, 0);
    var sitting = cur.bodyY < -0.15;
    pv.position.y = sitting ? 0.80 + cur.bodyY : G.hip + cur.bodyY;
    pv.updateMatrixWorld(true);
    var root = E(cur.rootX, cur.rootY + rotY, 0);
    pv.quaternion.copy(root);
    pv.updateMatrixWorld(true);
    // deltas are taken in the pivot's frame, then carried into the world by the pivot's turn
    var spine = E(cur.spineX*0.8, cur.spineY, 0), sp3 = E(cur.spineX*0.27, cur.spineY/3, 0);
    var W = function(q){ return root.clone().multiply(q); };
    turn(G, 'Hips', W(new THREE.Quaternion()));
    turn(G, 'Spine', W(sp3)); turn(G, 'Spine1', W(sp3.clone().multiply(sp3)));
    turn(G, 'Spine2', W(spine));
    var head = E(cur.headX, cur.headY, cur.headZ);
    turn(G, 'Neck', W(spine.clone().multiply(E(cur.headX*0.4, cur.headY*0.4, cur.headZ*0.4))));
    turn(G, 'Head', W(spine.clone().multiply(head)));
    [['L', 'Left'], ['R', 'Right']].forEach(function(s){
      var x = s[0], n = s[1];
      turn(G, n + 'Shoulder', W(spine));
      var sh = spine.clone().multiply(E(cur['sh' + x + 'x'], x === 'R' ? cur.shRy : 0, cur['sh' + x + 'z']));
      turn(G, n + 'Arm', W(sh.clone().multiply(G.down[x + 'Arm'])));
      var el = sh.clone().multiply(E(cur['el' + x + 'x'], 0, cur['el' + x + 'z']));
      turn(G, n + 'ForeArm', W(el.clone().multiply(G.down[x + 'ForeArm'])));
      turn(G, n + 'Hand', W(el.clone().multiply(G.down[x + 'Hand'])));
      var hip = E(cur['hip' + x + 'x'], 0, 0), knee = hip.clone().multiply(E(cur['knee' + x + 'x'], 0, 0));
      turn(G, n + 'UpLeg', W(hip)); turn(G, n + 'Leg', W(knee));
      turn(G, n + 'Foot', W(sitting ? knee : E(0, 0, 0)));
    });
    // face: an open mouth while speaking, a smile from the mood's mouth curve; our Blender-built characters
    // also have vowel shapes (mouthO, mouthE), a frown, blinking lids (eyeBlink) and brows (browUp/Angry/Sad)
    var cl = function(v, a, b){ return Math.min(b, Math.max(a, v)); };
    var open = cl(cur.mouthOpen*1.6, 0, 1), smile = cl(cur.curve*1.2, 0, 1), vw = open > 0.04 ? (vowel || 0) : 0;
    var F = {mouthOpen: open*(1 - 0.5*Math.abs(vw)), mouthSmile: smile, mouthFrown: cl(-cur.curve*1.1, 0, 1),
             mouthO: cl(-vw, 0, 1)*open*1.4, mouthE: cl(vw, 0, 1)*open*1.4,
             eyeBlink: cl(1 - (cur.eyeOpen == null ? 1 : cur.eyeOpen)*(blinkMul == null ? 1 : blinkMul), 0, 1)*0.95,
             browUp: cl((cur.browY || 0)/0.016, 0, 1.4), browAngry: cl((cur.browTilt || 0)/0.45, 0, 1.2),
             browSad: cl(-(cur.browTilt || 0)/0.45, 0, 1.2)};
    G.morph.forEach(function(m){
      var d = m.morphTargetDictionary;
      for(var k in d) m.morphTargetInfluences[d[k]] = F[k] || 0;
    });
    // the held prop, at the right hand
    var want = PROP_FOR[action];
    for(var k in G.props) G.props[k].visible = (k === want);
    if(want && G.B.RightHand){
      pv.updateMatrixWorld(true);
      var hp = G.B.RightHand.getWorldPosition(new THREE.Vector3());
      var ep = G.B.RightForeArm.getWorldPosition(new THREE.Vector3());
      var dir = hp.clone().sub(ep).normalize();
      var pr = G.props[want];
      pr.position.copy(pv.worldToLocal(hp.clone().add(dir.multiplyScalar(0.07))));
      pr.rotation.set(want === 'phone' && (action === 'use_phone' || action === 'sit_phone') ? -0.9 : 0, 0, 0);
      if(want === 'book'){ pr.rotation.x = -1.1; pr.position.x += 0.06; }
    }
  }


  /* ---------------------------------------------------------------- furniture that comes with a 3D character
     (in the 3D rooms): a sofa they sit on and a bed they sleep in. o.furn = {type:'sofa'|'bed', dx (3D units from
     the character to the furniture's spot), seated / face}. */
  var FURN = null, FURN_BED_LIFT = 0.44;
  function buildFurniture(){
    var F = {sofa: new THREE.Group(), bed: new THREE.Group()};
    var fab = mat(0x2f6f73, 0.85), fab2 = mat(0x3b8589, 0.85), leg = mat(0x3a2a20, 0.5), pil = mat(0xf2c14e, 0.8);
    function bx(g, w, h, d, m, x, y, z, r){
      var b = new THREE.Mesh(new THREE.BoxGeometry(w, h, d), m); b.position.set(x, y, z);
      b.castShadow = true; b.receiveShadow = true; g.add(b); return b;
    }
    function soft(g, w, h, d, m, x, y, z){                 /* a cushion: a box with rounded edges */
      var geo = new THREE.BoxGeometry(w, h, d, 6, 4, 6), p = geo.attributes.position, v = new THREE.Vector3();
      var r = Math.min(w, h, d)*0.42;
      for(var i = 0; i < p.count; i++){
        v.fromBufferAttribute(p, i);
        var ix = Math.max(Math.abs(v.x) - (w/2 - r), 0)*Math.sign(v.x), iy = Math.max(Math.abs(v.y) - (h/2 - r), 0)*Math.sign(v.y),
            iz = Math.max(Math.abs(v.z) - (d/2 - r), 0)*Math.sign(v.z), n = Math.sqrt(ix*ix + iy*iy + iz*iz);
        if(n > 0){ var c = r/n; v.set(v.x - ix + ix*c, v.y - iy + iy*c, v.z - iz + iz*c); }
        p.setXYZ(i, v.x, v.y, v.z);
      }
      geo.computeVertexNormals();
      var b = new THREE.Mesh(geo, m); b.position.set(x, y, z); b.castShadow = true; b.receiveShadow = true; g.add(b); return b;
    }
    /* sofa: two seats; the front of the seat at z 0.45, so a sitter's hips (at the origin) rest on it */
    var S = F.sofa, W = 1.9;
    bx(S, W, 0.22, 0.86, fab, 0, 0.2, 0.02);                                   /* base */
    soft(S, W/2 - 0.12, 0.17, 0.74, fab2, -W/4 + 0.03, 0.38, 0.07);           /* seat cushions */
    soft(S, W/2 - 0.12, 0.17, 0.74, fab2, W/4 - 0.03, 0.38, 0.07);
    soft(S, W - 0.1, 0.62, 0.22, fab, 0, 0.62, -0.33);                         /* back */
    soft(S, W/2 - 0.16, 0.44, 0.16, fab2, -W/4 + 0.03, 0.66, -0.19).rotation.x = -0.12;   /* back cushions */
    soft(S, W/2 - 0.16, 0.44, 0.16, fab2, W/4 - 0.03, 0.66, -0.19).rotation.x = -0.12;
    [-1, 1].forEach(function(s){
      soft(S, 0.2, 0.5, 0.88, fab, s*(W/2 + 0.02), 0.4, 0.02);                  /* arms */
      [-0.36, 0.38].forEach(function(z){
        var l = new THREE.Mesh(new THREE.CylinderGeometry(0.025, 0.018, 0.1, 10), leg);
        l.position.set(s*(W/2 - 0.02), 0.05, z); S.add(l);
      });
    });
    soft(S, 0.36, 0.34, 0.12, pil, -W/2 + 0.32, 0.62, -0.1).rotation.set(-0.2, 0.25, 0.12);    /* throw pillow */
    /* bed: long axis along z, the head end at -z (where a sleeper's head lies) */
    var B = F.bed, wood = mat(0x8a5a36, 0.55), sheet = mat(0xf3f1ec, 0.7), blanket = mat(0x4a6fa5, 0.85);
    bx(B, 1.1, 0.3, 2.1, wood, 0, 0.2, 0);                                     /* frame */
    bx(B, 1.2, 0.95, 0.08, wood, 0, 0.48, -1.07);                              /* headboard */
    bx(B, 1.2, 0.45, 0.06, wood, 0, 0.27, 1.07);                               /* footboard */
    soft(B, 1.04, 0.2, 2.0, sheet, 0, 0.42, 0);                                /* mattress */
    soft(B, 0.6, 0.13, 0.34, mat(0xffffff, 0.75), 0, 0.57, -0.78);             /* pillow */
    F.blanket = soft(B, 1.1, 0.24, 1.12, blanket, 0, 0.62, 0.42);              /* blanket over the legs */
    F.bedSurface = 0.52;
    [F.sofa, F.bed].forEach(function(g){ g.visible = false; scene.add(g); });
    return F;
  }
  function placeFurniture(o, cur, rotY){
    if(!FURN) FURN = buildFurniture();
    var f = o.furn, S = FURN.sofa, B = FURN.bed;
    S.visible = B.visible = false;
    if(!f || f.type === 'seat' || f.type === 'car') return 0;   /* 'car': on a flat-drawn car seat, no stool; 'seat': sitting on a flat-drawn seat (log, chair, sofa) */
    if(f.type === 'sofa'){                             /* the sitter's hips (the origin) rest on the seat */
      S.visible = true; S.position.set(0, 0, 0); S.rotation.set(0, 0, 0);
      return 1.2;
    }
    B.visible = true;                                  /* the bed along the sleeper's body, hips at the origin */
    var th = (o.furnOnly || cur.sitUp) ? (f.call ? 0.1 : 0.9) + 0.42*(f.face || 1) : cur.rootY + rotY, hd = 0.12;   /* on a call: turned toward us */
    B.rotation.set(0, th, 0);
    B.position.set(-Math.sin(th)*hd, 0, -Math.cos(th)*hd);
    return 1.35;
  }


  /* ---------------------------------------------------------------- the motorbike
     Front along +z, the rider's hips (the origin) on the seat; a pillion rider sits behind. Wheels turn while moving. */
  var BIKE = null;
  function buildBike(){
    var G = new THREE.Group(), K = {group: G, wheels: []};
    var paint = new THREE.MeshStandardMaterial({color: col(0xc0392b), roughness: 0.25, metalness: 0.35});
    var black = mat(0x1d1e22, 0.6), rubber = mat(0x18181a, 0.9), chrome = new THREE.MeshStandardMaterial({color: col(0xd9dde2), roughness: 0.18, metalness: 0.95});
    var grey = mat(0x5a5e66, 0.45), seatM = mat(0x241f1d, 0.55);
    K.paint = paint;
    function bx(w, h, d, m, x, y, z, parent){ var b = new THREE.Mesh(new THREE.BoxGeometry(w, h, d), m); b.position.set(x, y, z); b.castShadow = true; (parent || G).add(b); return b; }
    function cy(r1, r2, h, m, x, y, z, parent, seg){ var c = new THREE.Mesh(new THREE.CylinderGeometry(r1, r2, h, seg || 16), m); c.position.set(x, y, z); c.castShadow = true; (parent || G).add(c); return c; }
    function rod(a, b, r, m){                                  /* a cylinder from point a to point b */
      var va = new THREE.Vector3().fromArray(a), vb = new THREE.Vector3().fromArray(b), d = vb.clone().sub(va);
      var c = new THREE.Mesh(new THREE.CylinderGeometry(r, r, d.length(), 12), m);
      c.position.copy(va).add(vb).multiplyScalar(0.5);
      c.quaternion.setFromUnitVectors(new THREE.Vector3(0, 1, 0), d.normalize()); c.castShadow = true; G.add(c); return c;
    }
    var R = 0.31, AY = 0.31 - 0.84;                            /* wheel radius; axle height below the hips */
    [[0.72, 'front'], [-0.66, 'rear']].forEach(function(w){
      var wg = new THREE.Group(); wg.position.set(0, AY, w[0]); G.add(wg);
      var spin = new THREE.Group(); spin.rotation.z = Math.PI/2; wg.add(spin);
      var tyre = new THREE.Mesh(new THREE.TorusGeometry(R - 0.055, 0.06, 14, 36), rubber); tyre.rotation.y = Math.PI/2; tyre.castShadow = true;
      var rot = new THREE.Group(); rot.add(tyre); wg.add(rot);
      var rim = new THREE.Mesh(new THREE.TorusGeometry(R - 0.11, 0.018, 8, 30), chrome); rim.rotation.y = Math.PI/2; rot.add(rim);
      for(var k = 0; k < 6; k++){                              /* alloy spokes */
        var sp = new THREE.Mesh(new THREE.BoxGeometry(0.02, R - 0.12, 0.035), grey);
        sp.position.set(0, 0, 0); sp.geometry.translate(0, (R - 0.12)/2, 0); sp.rotation.x = k/6*Math.PI*2; rot.add(sp);
      }
      var hub = new THREE.Mesh(new THREE.CylinderGeometry(0.05, 0.05, 0.12, 14), chrome); hub.rotation.z = Math.PI/2; rot.add(hub);
      var disc = new THREE.Mesh(new THREE.CylinderGeometry(0.12, 0.12, 0.01, 24), chrome); disc.rotation.z = Math.PI/2; disc.position.x = 0.07; rot.add(disc);
      K.wheels.push(rot);
      var guard = new THREE.Mesh(new THREE.TorusGeometry(R + 0.03, 0.035, 8, 20, Math.PI*0.8), w[1] === 'front' ? paint : black);
      guard.rotation.y = Math.PI/2; guard.rotation.x = w[1] === 'front' ? 0.15 : -0.35; guard.position.set(0, AY, w[0]);
      guard.rotation.order = 'YXZ'; guard.rotation.set(0, Math.PI/2, Math.PI*0.1 + (w[1] === 'front' ? 0.15 : -0.35));
      G.add(guard);
    });
    /* frame, engine, exhaust */
    rod([0, AY, -0.66], [0, -0.1, -0.15], 0.03, black);                       /* swing arm */
    rod([0, -0.32, 0.38], [0, 0.0, 0.32], 0.035, black);                      /* down tube */
    bx(0.26, 0.3, 0.36, grey, 0, -0.32, 0.08);                                /* engine */
    for(var f = 0; f < 4; f++) bx(0.3, 0.025, 0.3, chrome, 0, -0.22 + f*0.045, 0.2);   /* cylinder fins */
    cy(0.11, 0.11, 0.06, chrome, 0.14, -0.36, 0.05).rotation.z = Math.PI/2;   /* clutch cover */
    rod([0.1, -0.4, 0.26], [0.17, -0.5, -0.05], 0.03, chrome);                /* exhaust pipe */
    rod([0.17, -0.5, -0.05], [0.2, -0.38, -0.75], 0.055, chrome);             /* silencer */
    /* tank, side panel, seat, tail */
    var tank = new THREE.Mesh(new THREE.SphereGeometry(0.2, 24, 16), paint); tank.scale.set(1.05, 0.72, 1.45); tank.position.set(0, 0.02, 0.33); tank.castShadow = true; G.add(tank);
    bx(0.24, 0.2, 0.34, paint, 0, -0.14, -0.14);                              /* side panel */
    var seat = new THREE.Mesh(new THREE.BoxGeometry(0.3, 0.1, 0.82, 4, 2, 8), seatM); seat.position.set(0, -0.06, -0.3); seat.castShadow = true; G.add(seat);
    bx(0.2, 0.08, 0.3, paint, 0, -0.04, -0.82);                               /* tail */
    var tl = bx(0.14, 0.05, 0.02, new THREE.MeshBasicMaterial({color: col(0xff2a2a)}), 0, -0.04, -0.975);
    bx(0.2, 0.12, 0.01, mat(0xf4f1ea, 0.5), 0, -0.2, -1.0);                    /* number plate */
    rod([-0.16, -0.08, -0.55], [-0.16, -0.08, -0.85], 0.012, chrome);           /* grab rail */
    rod([0.16, -0.08, -0.55], [0.16, -0.08, -0.85], 0.012, chrome);
    /* front: forks, handlebar, headlight, mirrors */
    [-0.1, 0.1].forEach(function(x){ rod([x, AY, 0.72], [x, 0.22, 0.52], 0.028, chrome); });
    bx(0.26, 0.05, 0.06, black, 0, 0.22, 0.52);                               /* top clamp */
    rod([-0.36, 0.3, 0.44], [0.36, 0.3, 0.44], 0.016, chrome);                /* handlebar */
    [-0.36, 0.36].forEach(function(x){
      cy(0.022, 0.022, 0.12, rubber, x + Math.sign(x)*0.03, 0.3, 0.44).rotation.z = Math.PI/2;   /* grips */
      rod([x*0.8, 0.3, 0.46], [x*0.95, 0.52, 0.42], 0.008, chrome);             /* mirror stems */
      var mir = new THREE.Mesh(new THREE.CylinderGeometry(0.05, 0.05, 0.015, 16), chrome); mir.rotation.x = Math.PI/2; mir.position.set(x*0.95, 0.54, 0.42); G.add(mir);
    });
    var hl = new THREE.Mesh(new THREE.SphereGeometry(0.1, 20, 14, 0, Math.PI*2, 0, Math.PI/2), chrome); hl.rotation.x = Math.PI/2; hl.position.set(0, 0.12, 0.62); G.add(hl);
    var lens = new THREE.Mesh(new THREE.CircleGeometry(0.085, 20), new THREE.MeshBasicMaterial({color: col(0xfff6d8)})); lens.position.set(0, 0.12, 0.625); G.add(lens);
    cy(0.035, 0.035, 0.05, chrome, 0, 0.32, 0.5);                             /* speedometer */
    [-1, 1].forEach(function(s){                                              /* footpegs: rider and pillion */
      rod([s*0.12, -0.42, 0.12], [s*0.24, -0.42, 0.12], 0.015, chrome);
      rod([s*0.12, -0.34, -0.42], [s*0.22, -0.34, -0.42], 0.012, chrome);
    });
    var stand = rod([0.1, -0.45, -0.05], [0.26, -0.84, -0.12], 0.014, black); K.stand = stand;
    G.visible = false; scene.add(G);
    return K;
  }
  /* A motorbike made in another app (assets/models/motorbike.glb, kept local): laid along +z, scaled to `len` long,
     its seat top `seat` above the ground placed at the rider's hips. o: {len, flip, seatY, dz, wheelMat, kind} from three_d.BIKE_GLB;
     kind 'scooter' replaces the scooter instead. */
  /* The wheels of a motorbike file, cut out of the mesh painted with material `name` (both tyres in one mesh):
     each triangle within a wheel's radius of its axle goes into a group that turns about the axle. */
  function wheelsOf(model, name){
    var src = null, out = [];
    model.traverse(function(n){ if(!src && n.isMesh && n.material && n.material.name === name) src = n; });
    if(!src) return out;
    var g = src.geometry.index ? src.geometry.toNonIndexed() : src.geometry;
    g.computeBoundingBox();
    var bb = g.boundingBox, ext = [bb.max.x - bb.min.x, bb.max.y - bb.min.y, bb.max.z - bb.min.z];
    var L = ext.indexOf(Math.max.apply(null, ext)), rest = [0, 1, 2].filter(function(i){ return i !== L; });
    var U = ext[rest[0]] > ext[rest[1]] ? rest[0] : rest[1], Wd = rest[0] === U ? rest[1] : rest[0];
    var mn = bb.min.toArray(), mx = bb.max.toArray(), R = ext[U]/2;
    var centres = [mn[L] + R, mx[L] - R], up = mn[U] + R;
    var pos = g.attributes.position.array, names = Object.keys(g.attributes);
    var keep = {}, parts = [{}, {}];
    names.forEach(function(k){ keep[k] = []; parts[0][k] = []; parts[1][k] = []; });
    for(var t = 0; t < pos.length/9; t++){
      var cl = 0, cu = 0;
      for(var v = 0; v < 3; v++){ cl += pos[t*9 + v*3 + L]/3; cu += pos[t*9 + v*3 + U]/3; }
      var w = -1;
      for(var k = 0; k < 2; k++) if(Math.hypot(cl - centres[k], cu - up) < R*1.02) w = k;
      names.forEach(function(nm){
        var a = g.attributes[nm], is = a.itemSize, dst = w < 0 ? keep[nm] : parts[w][nm];
        for(var q = 0; q < 3*is; q++) dst.push(a.array[t*3*is + q]);
      });
    }
    function geo(d){ var r = new THREE.BufferGeometry();
      names.forEach(function(nm){ r.setAttribute(nm, new THREE.BufferAttribute(new Float32Array(d[nm]), g.attributes[nm].itemSize)); }); return r; }
    src.geometry = geo(keep);
    var ax = new THREE.Vector3().setComponent(Wd, 1);
    for(var k = 0; k < 2; k++){
      var c = new THREE.Vector3().setComponent(L, centres[k]).setComponent(U, up), wg = geo(parts[k]);
      wg.translate(-c.x, -c.y, -c.z);
      var hold = new THREE.Group(); hold.position.copy(c);
      hold.quaternion.setFromUnitVectors(new THREE.Vector3(1, 0, 0), ax);     /* its x axis along the axle */
      wg.applyMatrix4(new THREE.Matrix4().makeRotationFromQuaternion(hold.quaternion.clone().invert()));
      var spin = new THREE.Group(), wm = new THREE.Mesh(wg, src.material); wm.castShadow = true; wm.frustumCulled = false;
      spin.add(wm); hold.add(spin); src.add(hold); out.push(spin);
    }
    return out;
  }
  /* The handlebar grips of a vehicle file (in its group's frame, the rider's hips at the origin): the outermost points
     ahead of the rider between seat height and mirror height, each brought a hand's width in from the bar end. */
  function gripsOf(W){
    W.updateMatrixWorld(true);
    var best = [null, null], v = new THREE.Vector3();
    W.traverse(function(n){
      if(!n.isMesh) return;
      var p = n.geometry.attributes.position;
      for(var i = 0; i < p.count; i++){
        v.fromBufferAttribute(p, i).applyMatrix4(n.matrixWorld);
        if(v.z < 0.15 || v.y < 0.12 || v.y > 0.55) continue;
        var k = v.x < 0 ? 0 : 1;
        if(!best[k] || Math.abs(v.x) > Math.abs(best[k].x)) best[k] = v.clone();
      }
    });
    return best.map(function(b, k){ return b ? [b.x - (k ? 0.06 : -0.06), b.y, b.z] : null; });
  }
  var VEH = {};                                      /* vehicles from .glb files, by key ('bike', 'scooter:built', ...) */
  function loadBikeGLB(b64, o){
    if(!renderer) init();
    return new Promise(function(res, rej){
      new THREE.GLTFLoader().parse(b64buf(b64), '', function(gltf){ try {
        var m = gltf.scene; m.updateMatrixWorld(true);
        var box = new THREE.Box3().setFromObject(m), sz = box.getSize(new THREE.Vector3()), c = box.getCenter(new THREE.Vector3());
        var along = sz.x > sz.z ? 'x' : 'z', L = along === 'x' ? sz.x : sz.z, sc = (o.len || 2.05)/L;
        m.position.set(-c.x, -box.min.y, -c.z);
        var spin = new THREE.Group(); spin.add(m);
        spin.rotation.y = (along === 'x' ? Math.PI/2 : 0) + (o.flip ? Math.PI : 0);
        var G = new THREE.Group(); spin.scale.setScalar(sc); G.add(spin);
        G.position.set(0, -0.84 - (o.seatY || 0), o.dz || 0);
        m.traverse(function(n){ if(n.isMesh){ n.castShadow = true; n.frustumCulled = false;
          if(n.material && n.material.map) n.material.map.encoding = THREE.sRGBEncoding; } });
        var W = new THREE.Group(); W.add(G); W.visible = false; scene.add(W);
        var K = {group: W, wheels: o.wheelMat ? wheelsOf(m, o.wheelMat) : [], paint: {}, stand: new THREE.Object3D(), glb: true};
        m.traverse(function(n){                       /* our Blender-built vehicles: Wheel* objects turn, "Paint" takes the colour */
          if(/^Wheel/.test(n.name) && !(n.parent && /^Wheel/.test(n.parent.name)) && K.wheels.indexOf(n) < 0) K.wheels.push(n);
          if(n.isMesh && n.material && n.material.name === 'Paint') K.paint = n.material;
        });
        K.grips = o.grips || gripsOf(W).map(function(g, k){ return g && [g[0] + (k ? -1 : 1)*(o.gripIn || 0), g[1] + (o.gripDy || 0), g[2]]; });
        VEH[o.kind] = K;
        res(true);
      } catch(e){ rej(String(e && e.stack || e)); } }, function(e){ rej(String(e)); });
    });
  }
  /* ---------------------------------------------------------------- the scooter
     Same frame as the motorbike (front along +z, the rider's hips at the origin): small wheels, a curved front apron,
     a flat floorboard for the rider's feet, a long seat and a rounded body over the rear wheel. */
  var SCOOTER = null;
  function buildScooter(){
    var G = new THREE.Group(), K = {group: G, wheels: []};
    var paint = new THREE.MeshStandardMaterial({color: col(0xf48fb1), roughness: 0.18, metalness: 0.25});
    var black = mat(0x1d1e22, 0.6), rubber = mat(0x18181a, 0.9), chrome = new THREE.MeshStandardMaterial({color: col(0xe4e7ec), roughness: 0.12, metalness: 0.95});
    var grey = mat(0x4a4e56, 0.5), seatM = mat(0x5a3a2a, 0.6), seatT = mat(0xe8dcc8, 0.6), cream = mat(0xf6efe4, 0.5);
    var amber = new THREE.MeshBasicMaterial({color: col(0xffa020)}), redL = new THREE.MeshBasicMaterial({color: col(0xff2a2a)});
    K.paint = paint;
    function add(m, x, y, z){ m.position.set(x, y, z); m.castShadow = true; G.add(m); return m; }
    function bx(w, h, d, m, x, y, z){ return add(new THREE.Mesh(new THREE.BoxGeometry(w, h, d), m), x, y, z); }
    function rod(a, b, r, m){
      var va = new THREE.Vector3().fromArray(a), vb = new THREE.Vector3().fromArray(b), d = vb.clone().sub(va);
      var c = new THREE.Mesh(new THREE.CylinderGeometry(r, r, d.length(), 12), m);
      c.position.copy(va).add(vb).multiplyScalar(0.5);
      c.quaternion.setFromUnitVectors(new THREE.Vector3(0, 1, 0), d.normalize()); c.castShadow = true; G.add(c); return c;
    }
    function side(pts, width, bevel, m){       /* a side profile (z, y) pairs, given thickness across x, rounded edges */
      var sh = new THREE.Shape(); sh.moveTo(pts[0][0], pts[0][1]);
      for(var i = 1; i < pts.length; i++){
        var p = pts[i];
        if(p.length === 4) sh.quadraticCurveTo(p[0], p[1], p[2], p[3]); else sh.lineTo(p[0], p[1]);
      }
      var g = new THREE.ExtrudeGeometry(sh, {depth: width - 2*bevel, bevelEnabled: true, bevelThickness: bevel, bevelSize: bevel, bevelSegments: 5, curveSegments: 18});
      g.translate(0, 0, -(width - 2*bevel)/2);
      var mesh = new THREE.Mesh(g, m); mesh.rotation.y = -Math.PI/2; mesh.castShadow = true; G.add(mesh);
      mesh.rotation.y = Math.PI/2; mesh.scale.x = -1;   /* shape x = forward (+z) */
      return mesh;
    }
    var R = 0.22, AY = R - 0.84;
    [[0.66, 'front'], [-0.56, 'rear']].forEach(function(w){
      var wg = new THREE.Group(); wg.position.set(0, AY, w[0]); G.add(wg);
      var rot = new THREE.Group(); wg.add(rot);
      var tyre = new THREE.Mesh(new THREE.TorusGeometry(R - 0.065, 0.068, 16, 36), rubber); tyre.rotation.y = Math.PI/2; tyre.castShadow = true; rot.add(tyre);
      [-1, 1].forEach(function(sx){                                           /* white walls */
        var ww = new THREE.Mesh(new THREE.RingGeometry(R - 0.12, R - 0.065, 32), cream); ww.rotation.y = Math.PI/2; ww.position.x = sx*0.062; if(sx < 0) ww.rotation.y = -Math.PI/2; rot.add(ww);
      });
      var rim = new THREE.Mesh(new THREE.CylinderGeometry(R - 0.12, R - 0.12, 0.11, 28), chrome); rim.rotation.z = Math.PI/2; rot.add(rim);
      var cap = new THREE.Mesh(new THREE.CylinderGeometry(0.045, 0.045, 0.13, 16), grey); cap.rotation.z = Math.PI/2; rot.add(cap);
      for(var k = 0; k < 5; k++){                                             /* bolt heads, so the turning shows */
        var bh = new THREE.Mesh(new THREE.SphereGeometry(0.014, 8, 6), grey);
        var an = k/5*Math.PI*2; bh.position.set(0.058, Math.cos(an)*0.06, Math.sin(an)*0.06); rot.add(bh);
        var bh2 = bh.clone(); bh2.position.x = -0.058; rot.add(bh2);
      }
      K.wheels.push(rot);
    });
    /* the front fender: a rounded shell over the front wheel */
    var fen = new THREE.Mesh(new THREE.SphereGeometry(0.2, 24, 16, 0, Math.PI*2, 0, Math.PI*0.42), paint);
    fen.scale.set(0.75, 0.9, 1.25); add(fen, 0, AY + 0.1, 0.68);
    rod([0, AY, 0.66], [0, -0.42, 0.6], 0.035, black);                        /* the fork */
    /* the apron: a curved front shield, from the floor up to the handlebar */
    side([[0.38, -0.5], [0.47, -0.5], [0.6, -0.2, 0.58, 0.05], [0.56, 0.24], [0.5, 0.24], [0.52, 0.05, 0.42, -0.2], [0.38, -0.42]], 0.46, 0.035, paint);
    side([[0.4, -0.44], [0.42, -0.44], [0.53, -0.18, 0.52, 0.05], [0.5, 0.2], [0.49, 0.2], [0.5, 0.05, 0.4, -0.2]], 0.36, 0.01, cream);
    /* floorboard with rubber strips */
    side([[-0.12, -0.56], [0.46, -0.56], [0.46, -0.48], [-0.12, -0.48]], 0.38, 0.015, grey);
    for(var r = 0; r < 5; r++) bx(0.34, 0.012, 0.03, black, 0, -0.47, -0.04 + r*0.1);
    /* the rear cowl: one smooth body over the engine and the rear wheel */
    side([[-0.12, -0.56], [-0.12, -0.1], [-0.4, -0.02, -0.7, -0.08], [-0.94, -0.14, -0.88, -0.36], [-0.84, -0.44, -0.74, -0.42],
          [-0.34, -0.42], [-0.26, -0.42, -0.24, -0.56]], 0.42, 0.06, paint);
    side([[-0.18, -0.21], [-0.4, -0.16, -0.72, -0.2], [-0.72, -0.17], [-0.4, -0.13, -0.18, -0.18]], 0.45, 0.004, chrome);   /* chrome trim */
    var badge = new THREE.Mesh(new THREE.CircleGeometry(0.035, 16), chrome); add(badge, 0.232, -0.3, -0.5); badge.rotation.y = Math.PI/2;
    var badge2 = badge.clone(); badge2.position.x = -0.232; badge2.rotation.y = -Math.PI/2; G.add(badge2);
    /* seat: a long padded saddle, two-tone, on top of the cowl */
    side([[0.06, -0.1], [0.06, -0.04, 0.0, 0.0], [-0.62, 0.01], [-0.76, 0.01, -0.76, -0.07], [-0.74, -0.1]], 0.32, 0.04, seatM);
    side([[0.08, -0.12], [-0.78, -0.12], [-0.78, -0.09], [0.08, -0.09]], 0.36, 0.01, seatT);
    rod([-0.12, -0.06, -0.74], [-0.12, -0.06, -0.92], 0.012, chrome); rod([0.12, -0.06, -0.74], [0.12, -0.06, -0.92], 0.012, chrome);
    rod([-0.12, -0.06, -0.92], [0.12, -0.06, -0.92], 0.012, chrome);
    bx(0.16, 0.06, 0.03, redL, 0, -0.22, -0.875);                             /* tail light */
    [-1, 1].forEach(function(sx){ bx(0.04, 0.03, 0.03, amber, sx*0.14, -0.2, -0.87); });   /* rear indicators */
    bx(0.18, 0.1, 0.01, cream, 0, -0.36, -0.885);                             /* number plate */
    rod([0.13, -0.6, -0.3], [0.16, -0.58, -0.74], 0.04, chrome);              /* exhaust */
    /* handlebar: a rounded cowl with a round chrome-ringed headlamp */
    var cowl = new THREE.Mesh(new THREE.SphereGeometry(0.15, 24, 16), paint); cowl.scale.set(1.9, 0.62, 0.95); add(cowl, 0, 0.32, 0.47);
    var ring = new THREE.Mesh(new THREE.TorusGeometry(0.07, 0.014, 10, 28), chrome); add(ring, 0, 0.32, 0.6);
    var lamp = new THREE.Mesh(new THREE.CircleGeometry(0.068, 24), new THREE.MeshBasicMaterial({color: col(0xfff6d8)})); add(lamp, 0, 0.32, 0.598);
    [-1, 1].forEach(function(sx){
      rod([sx*0.26, 0.32, 0.45], [sx*0.38, 0.32, 0.44], 0.02, black);         /* grips */
      bx(0.04, 0.03, 0.03, amber, sx*0.24, 0.31, 0.6);                        /* front indicators */
      rod([sx*0.2, 0.36, 0.46], [sx*0.27, 0.58, 0.42], 0.008, chrome);        /* mirrors */
      var mir = new THREE.Mesh(new THREE.CylinderGeometry(0.048, 0.048, 0.015, 18), chrome); mir.rotation.x = Math.PI/2; add(mir, sx*0.28, 0.6, 0.42);
      rod([sx*0.14, -0.38, -0.42], [sx*0.24, -0.38, -0.42], 0.012, chrome);   /* pillion pegs */
    });
    var hornG = new THREE.Mesh(new THREE.CircleGeometry(0.045, 18), chrome); add(hornG, 0, 0.02, 0.585);   /* horn grille on the apron */
    K.stand = rod([0.08, -0.56, -0.2], [0.14, -0.84, -0.26], 0.014, black);
    G.visible = false; scene.add(G);
    return K;
  }
  /* riding: seated astride, feet on the pegs, hands on the bars (a gesture takes the hands off while standing still) */
  var HANDS_FREE = {wave:1, point:1, talk:1, explain:1, shrug:1, think:1, facepalm:1, cheer:1, clap:1, thumbs_up:1,
                    ok_sign:1, phone_call:1, stop:1, wipe_tears:1, arms_crossed:1};
  function ridePose(tg, action, t, moving, pillion, hug){
    tg.bodyY = 0.1 + (moving ? 0.006*Math.sin(t*14) : 0); tg.rootX = 0;
    tg.hipLx = tg.hipRx = -1.25; tg.kneeLx = tg.kneeRx = 1.45;
    tg.spineX = pillion ? 0.08 : 0.2; tg.spineY = 0;
    if(pillion && hug){                              /* clinging on: arms right round the rider, cheek on their back */
      var sq = 0.04*Math.sin(t*2.2);
      tg.spineX = 0.5; tg.headX = 0.45; tg.headZ = 0.5 + sq; tg.headY = 0;
      tg.shLx = tg.shRx = -1.0; tg.shLz = 0.5; tg.shRz = -0.5; tg.elLx = tg.elRx = -1.2; tg.elLz = 0; tg.elRz = 0;
      tg.kneeLx = tg.kneeRx = 1.25; tg.hipLx = tg.hipRx = -1.15;
      return;
    }
    if(pillion){                                     /* hands on the rider's waist */
      tg.shLx = tg.shRx = -0.75; tg.shLz = 0.32; tg.shRz = -0.32; tg.elLx = tg.elRx = -0.75; tg.elLz = tg.elRz = 0;
      tg.kneeLx = tg.kneeRx = 1.25; tg.hipLx = tg.hipRx = -1.15;
      return;
    }
    if(moving || !HANDS_FREE[action]){
      tg.shLx = tg.shRx = -1.05; tg.shLz = 0.36; tg.shRz = -0.36; tg.elLx = tg.elRx = -0.35; tg.elLz = tg.elRz = 0; tg.shRy = 0;
      if(!moving) tg.headY = 0.25*Math.sin(t*0.7);
    } else {                                         /* one hand stays on the bar */
      tg.shLx = -1.05; tg.shLz = 0.36; tg.elLx = -0.35; tg.elLz = 0;
    }
  }

  /* Turn a built rider's shoulders and elbows until each palm is on its grip (world points; gL on the rider's left).
     leftOnly: the right hand is busy (waving, talking), only the left stays on the bar. */
  function gripReach(rig, gL, gR, leftOnly){
    if(!rig || !rig.J) return;
    rig.root.updateMatrixWorld(true);
    var hy = (rig.handY || -0.275), V = THREE.Vector3;
    [[rig.J.armL, gR], [rig.J.armR, gL]].forEach(function(q, side){
      var A = q[0], g = q[1];
      if(!g || (leftOnly && side === 1)) return;
      var tip = new V();
      function err(){ A.sh.updateMatrixWorld(true); A.el.localToWorld(tip.set(0, hy, 0.03)); return tip.distanceTo(g); }
      var P = [[A.sh.rotation, 'x', -3.0, 0.6], [A.sh.rotation, 'z', -1.4, 1.4], [A.el.rotation, 'x', -2.4, 0], [A.sh.rotation, 'y', -0.8, 0.8]];
      var e = err(), st = 0.3;
      for(var it = 0; it < 60 && st > 0.002; it++){
        var better = false;
        P.forEach(function(p){
          [st, -st].forEach(function(d){
            var old = p[0][p[1]], nv = Math.max(p[2], Math.min(p[3], old + d));
            if(nv === old) return;
            p[0][p[1]] = nv; var e2 = err();
            if(e2 < e - 1e-5){ e = e2; better = true; } else p[0][p[1]] = old;
          });
        });
        if(!better) st *= 0.5;
      }
      err();
      if(A.hand) ChintuDesign.handPose(A.hand, 'grip', rig.t || 0);
    });
  }

  /* The same for a rigged .glb rider: small extra turns of the upper arm (3 axes) and forearm (2 axes) until the
     palm (between the wrist and the knuckles) is on the grip. */
  function gripReachGLB(G, gL, gR, leftOnly){
    G.pivot.updateMatrixWorld(true);
    [['Left', gR], ['Right', gL]].forEach(function(q, side){
      var A = G.B[q[0] + 'Arm'], F = G.B[q[0] + 'ForeArm'], H = G.B[q[0] + 'Hand'], g = q[1];
      if(!A || !F || !H || !g || (leftOnly && side === 1)) return;
      var K = G.B[q[0] + 'HandMiddle1'] || null, qa = A.quaternion.clone(), qf = F.quaternion.clone();
      var x = [0, 0, 0, 0, 0], AX = [new THREE.Vector3(1,0,0), new THREE.Vector3(0,1,0), new THREE.Vector3(0,0,1)];
      var a = new THREE.Vector3(), b = new THREE.Vector3(), t = new THREE.Quaternion();
      function set(){
        A.quaternion.copy(qa);
        for(var i = 0; i < 3; i++) A.quaternion.multiply(t.setFromAxisAngle(AX[i], x[i]));
        F.quaternion.copy(qf).multiply(t.setFromAxisAngle(AX[0], x[3])).multiply(t.setFromAxisAngle(AX[2], x[4]));
        A.updateMatrixWorld(true);
        H.getWorldPosition(a);
        if(K){ K.getWorldPosition(b); a.lerp(b, 0.7); }
        return a.distanceTo(g);
      }
      var e = set(), st = 0.3;
      for(var it = 0; it < 70 && st > 0.002; it++){
        var better = false;
        for(var i = 0; i < 5; i++) [st, -st].forEach(function(d){
          var old = x[i]; x[i] = Math.max(-2.6, Math.min(2.6, old + d));
          var e2 = set(); if(e2 < e - 1e-5){ e = e2; better = true; } else x[i] = old;
        });
        if(!better) st *= 0.5;
      }
      set();
      G.morph.forEach(function(m){ var d = m.morphTargetDictionary; if(d['grip' + q[0]] != null) m.morphTargetInfluences[d['grip' + q[0]]] = 1; });
    });
  }

  /* ---------------------------------------------------------------- render one picture
     o = {kind, action, mood, t, mouth, blink (0 open .. 1 shut), rotY, ppu (pixels per unit), below (pixels from feet to
     frame bottom, or null)}. Returns {png, w, h, ax, ay}: a transparent PNG and the pixel position of the feet. */
  var HW0 = 1.15, TOP = 1.25, BOT = 1.0;
  /* 2.5D: flat cel shading in three tones and an ink outline (an inverted hull that follows the skin and face shapes) */
  var TOON_GRAD = null, NO_INK = /^(Eyes|Jaw|TeethUpper|MouthInside|Brows|Lashes|Hoops|Necklace|Bracelet|Lids)/;
  function inkW(name){ return /^Hands?/.test(name) ? 0.0011 : /^Head/.test(name) ? 0.0016 : 0.003; }
  function toonGrad(){
    if(TOON_GRAD) return TOON_GRAD;
    var d = new Uint8Array([165, 255, 255, 255]);
    TOON_GRAD = new THREE.DataTexture(d, 4, 1, THREE.LuminanceFormat);
    TOON_GRAD.minFilter = TOON_GRAD.magFilter = THREE.NearestFilter; TOON_GRAD.generateMipmaps = false; TOON_GRAD.needsUpdate = true;
    return TOON_GRAD;
  }
  function inkMat(skinned, morph, w){
    var m = new THREE.MeshBasicMaterial({color: col(0x231614), side: THREE.BackSide, skinning: skinned, morphTargets: morph});
    m.onBeforeCompile = function(sh){
      sh.vertexShader = sh.vertexShader.replace('#include <begin_vertex>', 'vec3 transformed = vec3(position) + normalize(normal) * ' + w.toFixed(5) + ';');
    };
    return m;
  }
  function setToon(glb, on){
    if(!!glb.toonOn === !!on) return;
    if(!glb.toon){
      var list = [];
      glb.pivot.traverse(function(n){ if(n.isMesh && !n.userData.ink) list.push(n); });
      glb.toon = list.map(function(n){
        var o = n.material, skinned = !!n.isSkinnedMesh, morph = !!n.morphTargetInfluences;
        var t = new THREE.MeshToonMaterial({color: o.color ? o.color.clone().multiplyScalar(0.86) : new THREE.Color(0.86, 0.86, 0.86), map: o.map || null,
          gradientMap: toonGrad(), skinning: skinned, morphTargets: morph, morphNormals: morph,
          transparent: o.transparent, opacity: o.opacity, side: o.side});
        if(o.emissive) t.emissive = o.emissive.clone();
        var ink = null;
        if(!NO_INK.test(n.name) && n.geometry.attributes.normal){
          ink = skinned ? new THREE.SkinnedMesh(n.geometry, inkMat(true, morph, inkW(n.name))) : new THREE.Mesh(n.geometry, inkMat(false, morph, inkW(n.name)));
          if(skinned) ink.bind(n.skeleton, n.bindMatrix);
          if(morph){ ink.morphTargetInfluences = n.morphTargetInfluences; ink.morphTargetDictionary = n.morphTargetDictionary; }
          ink.position.copy(n.position); ink.quaternion.copy(n.quaternion); ink.scale.copy(n.scale);
          ink.frustumCulled = false; ink.userData.ink = true; n.parent.add(ink);
        }
        return {n: n, orig: o, toon: t, ink: ink};
      });
    }
    glb.toon.forEach(function(e){ e.n.material = on ? e.toon : e.orig; if(e.ink) e.ink.visible = !!on; });
    glb.toonOn = !!on;
  }

  function render(o){
    if(!renderer) init();
    var glb = GLB[o.kind];
    if(glb) setToon(glb, o.toon);
    if(!glb && !CH[o.kind]) CH[o.kind] = build(o.kind);
    for(var k in CH) CH[k].root.visible = (k === o.kind) && !o.furnOnly;
    for(var g in GLB) GLB[g].pivot.visible = (g === o.kind) && !o.furnOnly;
    POSE_KIND = o.kind.split('@')[0].replace('+bandage', '');
    var cur = pose(o.t, o.action, o.mood, o.mouth, !!(o.furn && (o.furn.type === 'sofa' || o.furn.type === 'seat' || o.furn.type === 'car')));
    POSE_KIND = null;
    if(o.furn && o.furn.type === 'car'){ cur.headY -= 0.75*(o.rotY || 0); cur.spineY = (cur.spineY || 0) - 0.2*(o.rotY || 0); }   /* in the driver's seat: turned to the wheel, the face round to us */
    if(o.held === 'torch' && /^(idle|talk|walk|tiptoe|look_around|explain|shiver)$/.test(o.action)){
      cur.shRx = -1.25 + 0.04*Math.sin(o.t*1.3); cur.shRz = -0.1; cur.elRx = -0.25; cur.elRz = 0;   /* the torch held out ahead */
    }
    if(/^(thaila|jhola|sabzi_bag)$/.test(o.held || '') && /^(idle|talk|walk|tiptoe|look_around|explain|shiver|tired|panting|sigh)$/.test(o.action)){
      var sw = 0.05*Math.sin(o.t*(o.action === 'walk' ? 5 : 1.4));   /* both arms hanging down, dragged by the heavy thailas */
      cur.shRx = 0.04 + sw; cur.shRz = 0.16; cur.elRx = -0.12; cur.elRz = 0;
      cur.shLx = 0.04 - sw; cur.shLz = -0.16; cur.elLx = -0.12; cur.elLz = 0;
    }
    if(o.held === 'mic' && /^(idle|talk|explain|look_around|think|shrug)$/.test(o.action)){
      cur.shRx = -0.95; cur.shRz = 0.32; cur.elRx = -2.05; cur.elRz = 0.45;       /* the mic up at the chin */
    }
    if(o.held === 'mic' && o.action === 'facepalm'){
      /* the mic stays in the right hand, down at the side: the free left hand goes to the face */
      cur.shLx = -1.6; cur.shLz = -0.95; cur.elLx = -2.1; cur.elLz = 0; cur.headX = 0.22 + 0.05*Math.sin(o.t*7);
      cur.shRx = -0.35; cur.shRz = 0.12; cur.elRx = -1.1; cur.elRz = 0.2;
    }
    if(/^(flowers|rose)$/.test(o.held || '') && /^(idle|talk|explain|sad|look_around)$/.test(o.action)){
      /* proposing: the rose held out to them the whole time, a little tremble */
      var rw = 0.025*Math.sin(o.t*2.1);
      cur.shRx = -1.2 + rw; cur.shRz = 0.08; cur.elRx = -0.35; cur.elRz = 0;
    }
    if(o.held === 'mic_out' && !/^(sit|lie|sleep|bed|walk|ride)/.test(o.action)){
      /* an interviewer listening: the arm reached out, the mic held up at the other person's mouth */
      var mw = 0.02*Math.sin(o.t*1.7);
      cur.shRx = MICX[0] + mw; cur.shRz = MICX[1]; cur.elRx = MICX[2]; cur.elRz = MICX[3];
    }
    var onStool = /^(stool|on_stool)$/.test(o.held || '') && !o.bike && !/^(sit|lie|sleep|bed)/.test(o.action);
    if(onStool){
      var wb = Math.sin(o.t*2.6), wb2 = Math.sin(o.t*4.1 + 1);
      cur.shRx = -2.75 + 0.06*wb2; cur.shRz = -0.18; cur.elRx = -0.08; cur.elRz = 0;     /* the jar up at the shelf */
      cur.shLx = -0.35; cur.shLz = 1.1 + 0.25*wb; cur.elLx = -0.25; cur.elLz = 0;          /* the screwdriver out for balance */
      cur.spineZ = (cur.spineZ || 0) + 0.12*wb; cur.headZ = (cur.headZ || 0) - 0.1*wb;
      if(o.action === 'dizzy' || o.action === 'idle'){ cur.hipLx = -0.9; cur.kneeLx = 1.3; }   /* one foot up */
    }
    if(o.bike) ridePose(cur, o.action, o.t, !!o.bike.moving, false);
    if(o.bike && o.bike.kind === 'scooter'){ cur.hipLx = cur.hipRx = -1.3; cur.kneeLx = cur.kneeRx = 1.3; }   /* feet forward on the floorboard */
    if(o.bike && o.bike.look) cur.headY += o.bike.look*(o.mouth ? 1 : 0.75);   /* side-on: the face turned toward us */
    var inBed = o.furn && o.furn.type === 'bed' && (cur.rootX < -1 || cur.sitUp);
    if(inBed) cur.bodyY += FURN_BED_LIFT - 0.3*(cur.sitUp || 0);
    var shift = 0;                                     /* sitting up: the hips slide toward the pillow */
    if(inBed && cur.sitUp) shift = -0.42*cur.sitUp;
    var thb = (o.furn && o.furn.call ? 0.1 : 0.9) + 0.42*((o.furn && o.furn.face) || 1), sx = Math.sin(thb)*shift, sz = Math.cos(thb)*shift;
    if(glb){
      applyGLB(glb, cur, o.rotY || 0, o.action, o.t, 1 - 0.88*(o.blink || 0), o.vowel || 0);
      glb.pivot.position.x = sx; glb.pivot.position.z = sz;
    } else {
      var rig = CH[o.kind];
      rig.mood = o.mood; rig.t = o.t; rig.action = o.action; rig.vowel = o.vowel || 0; rig.held = o.held || null;
      apply(rig, cur, 1 - 0.88*(o.blink || 0), o.rotY || 0);
      rig.root.position.x = sx; rig.root.position.z = sz;
      effects(rig, o.action, MOODS[o.mood] || MOODS.neutral, o.t);
      if(onStool) rig.root.position.y += STEP_H;
    }
    if(!BIKE) BIKE = buildBike();
    if(!SCOOTER) SCOOTER = buildScooter();
    var isScoot = !!o.bike && o.bike.kind === 'scooter';
    for(var vq in VEH) VEH[vq].group.visible = false;
    var VKc = o.bike && o.bike.vkey ? VEH[o.bike.vkey] : null;
    SCOOTER.group.visible = isScoot && !o.furnOnly && !VKc;
    BIKE.group.visible = !!o.bike && !isScoot && !o.furnOnly && !VKc;
    var BIKE_ = BIKE; if(isScoot) BIKE = SCOOTER;
    if(VKc){ BIKE = VKc; VKc.group.visible = !o.furnOnly; }
    for(var pk in CH) if(pk.indexOf('#p') > 0) CH[pk].root.visible = false;
    if(o.bike){
      var ry = o.rotY || 0;
      BIKE.paint.color = col(o.bike.color || '#c0392b');
      BIKE.group.rotation.set(0, ry, 0); BIKE.group.position.set(0, 0.84, 0).add(new THREE.Vector3(Math.sin(ry)*0.08, 0, Math.cos(ry)*0.08));
      BIKE.wheels.forEach(function(w){ w.rotation.x = o.bike.moving ? -o.t*18 : 0; });
      BIKE.stand.visible = !o.bike.moving;
      if(BIKE.grips){   /* hands reach the file's own handlebar grips */
        BIKE.group.updateMatrixWorld(true);
        var gw = BIKE.grips.map(function(g){ return g && BIKE.group.localToWorld(new THREE.Vector3().fromArray(g)); });
        if(glb) gripReachGLB(glb, gw[0], gw[1], !o.bike.moving && !!HANDS_FREE[o.action]);
        else gripReach(CH[o.kind], gw[0], gw[1], !o.bike.moving && !!HANDS_FREE[o.action]);
      }
      if(o.bike.pillion){                              /* the pillion rider, behind on the seat */
        var PG = GLB[o.bike.pillion] && o.bike.pillion !== o.kind ? GLB[o.bike.pillion] : null;   /* a GLB character */
        var pkey = o.bike.pillion + '#p';
        if(!PG && !CH[pkey]) CH[pkey] = build(o.bike.pillion);
        var P = PG ? null : CH[pkey]; if(P) P.root.visible = true;
        var pc = pose(o.t + 1.3, 'idle', o.bike.pmood || 'happy', o.bike.pmouth ? o.bike.pmouth : null);
        ridePose(pc, 'idle', o.t, !!o.bike.moving, true, !!o.bike.phug);
        if(isScoot){ pc.hipLz = 0.4; pc.hipRz = -0.4; pc.kneeLx = pc.kneeRx = 1.1; }   /* astride the wide body: legs outside it, feet on the pegs */
        if(o.bike.look && !o.bike.phug) pc.headY += o.bike.look*(o.bike.pmouth ? 1 : 0.75);
        if(o.bike.look && o.bike.phug) pc.headY += o.bike.look*0.9;   /* cheek on the back, the face toward us */
        var pd = o.bike.phug ? 0.4 : 0.5;   /* clinging: pressed up close */
        if(PG){
          PG.pivot.visible = !o.furnOnly;
          applyGLB(PG, pc, ry, 'idle', o.t, 1 - 0.88*(o.blink || 0), 0);
          PG.pivot.position.x = -Math.sin(ry)*pd; PG.pivot.position.z = -Math.cos(ry)*pd + (o.bike.phug ? 0.14 : 0); PG.pivot.position.y += 0.02;
        } else {
          P.mood = o.bike.pmood || 'happy'; P.t = o.t; P.action = 'idle';
          apply(P, pc, 1 - 0.88*(o.blink || 0), ry);
          effects(P, 'idle', MOODS[o.bike.pmood || 'happy'] || MOODS.neutral, o.t);
          P.root.position.x = -Math.sin(ry)*pd; P.root.position.z = -Math.cos(ry)*pd + (o.bike.phug ? 0.14 : 0); P.root.position.y += 0.02;
        }
      }
    }
    BIKE = BIKE_;
    stool.visible = !o.bike && !o.furnOnly && (!o.furn || (o.furn.type === 'seat' && !o.furn.bare)) &&
      (o.furn || o.action === 'sit' || (o.action.indexOf('sit_') === 0 && o.action !== 'sit_sleep'));
    stepStool.visible = onStool && !o.furnOnly; stepStool.rotation.y = o.rotY || 0;
    if(onStool) stool.visible = false;
    var reach = placeFurniture(o, cur, o.rotY || 0);
    var HW = Math.max(HW0, reach || 0, o.bike ? 1.35 : 0);

    var target = new THREE.Vector3(0, TARGET_Y, 0);
    camera.position.set(0, TARGET_Y + 10*Math.cos(PHI), 10*Math.sin(PHI));
    camera.lookAt(target);
    camera.updateMatrixWorld();
    var feet = new THREE.Vector3(0, 0, 0).applyMatrix4(camera.matrixWorldInverse);
    var bot = BOT, TOPX = TOP + (onStool ? STEP_H + 0.1 : 0);
    if(o.below != null) bot = Math.max(-TOPX + 0.2, Math.min(BOT, -feet.y + o.below/o.ppu + 0.03));
    var W = Math.max(8, Math.min(4096, Math.round(2*HW*o.ppu)));
    var H = Math.max(8, Math.min(4096, Math.round((TOPX + bot)*o.ppu)));
    camera.left = -HW; camera.right = HW; camera.top = TOPX; camera.bottom = -bot;
    camera.updateProjectionMatrix();
    renderer.setSize(W, H, false);
    renderer.render(scene, camera);
    var ax = (feet.x + HW)/(2*HW)*W, ay = (TOPX - feet.y)/(TOPX + bot)*H;
    return {png: renderer.domElement.toDataURL('image/png'), w: W, h: H, ax: ax, ay: ay};
  }

  window.R3 = {render: render, kinds: Object.keys(MATS), loadGLB: loadGLB, loadBikeGLB: loadBikeGLB, grips: function(){ var r = {}; for(var k in VEH) r[k] = VEH[k].grips; return r; }, hasGLB: function(n){ return !!GLB[n]; }};
})();
