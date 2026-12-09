/* Chintu from his design page: the shaped head with a stubble layer, big eyes with patterned irises, glossy
   corneas and lids, 40 strand-textured hair clumps, a face rig of blended expressions (brows, lids, lips, teeth,
   tongue, cheeks), and hands with five jointed fingers. chars.js builds his body and calls these:
     ChintuDesign.head(headGroup, k)      -> the face rig, placed in the app's head group (k = design unit size)
     ChintuDesign.hand(elbowGroup, s, y, k) -> a jointed hand
     ChintuDesign.face(D, mood, cur, blink, t) and ChintuDesign.handPose(H, name, t) each frame.
   The page used three.js r147; this is the r128 version (own capsule geometry, no sheen). */
(function(){
  function col(c){ return new THREE.Color(c).convertSRGBToLinear(); }
  var V = function(x, y, z){ return new THREE.Vector3(x, y, z); };
  function canvasTex(n, draw, rep, srgb){
    var c = document.createElement('canvas'); c.width = c.height = n; draw(c.getContext('2d'), n);
    var t = new THREE.CanvasTexture(c);
    if(rep){ t.wrapS = t.wrapT = THREE.RepeatWrapping; t.repeat.set(rep, rep); }
    if(srgb) t.encoding = THREE.sRGBEncoding;
    return t;
  }
  var seed = 7; function rnd(){ seed = (seed*16807) % 2147483647; return seed/2147483647; }
  /* a capsule along y, centred on the origin (CapsuleGeometry arrived after r128) */
  function capGeo(r, len, cs, rs){
    var pts = [], i, a;
    for(i = 0; i <= cs; i++){ a = -Math.PI/2 + (i/cs)*Math.PI/2; pts.push(new THREE.Vector2(Math.cos(a)*r + 1e-5, Math.sin(a)*r - len/2)); }
    for(i = 0; i <= cs; i++){ a = (i/cs)*Math.PI/2; pts.push(new THREE.Vector2(Math.cos(a)*r + 1e-5, Math.sin(a)*r + len/2)); }
    return new THREE.LatheGeometry(pts, rs);
  }
  var TX = null;
  function textures(){
    if(TX) return TX;
    TX = {};
    TX.pores = canvasTex(256, function(x, n){ var d = x.createImageData(n, n);
      for(var i = 0; i < n*n; i++){ var v = 128 + (rnd() - 0.5)*150; d.data[i*4] = d.data[i*4+1] = d.data[i*4+2] = v; d.data[i*4+3] = 255; }
      x.putImageData(d, 0, 0); }, 7);
    TX.strands = canvasTex(256, function(x, n){ x.fillStyle = '#808080'; x.fillRect(0, 0, n, n);
      for(var i = 0; i < 500; i++){ x.fillStyle = 'rgba(' + (rnd() < 0.5 ? '255,255,255' : '0,0,0') + ',' + (0.15 + rnd()*0.3) + ')'; x.fillRect(0, rnd()*n, n, 1 + rnd()*1.5); } });
    TX.strands.wrapS = TX.strands.wrapT = THREE.RepeatWrapping; TX.strands.repeat.set(1, 2);
    TX.iris = canvasTex(256, function(x){
      var g = x.createRadialGradient(128, 128, 18, 128, 128, 128);
      [[0,'#1c0c04'],[0.22,'#7a4318'],[0.55,'#9a5b22'],[0.82,'#4a250b'],[0.93,'#1a0b03'],[1,'#0d0502']].forEach(function(s){ g.addColorStop(s[0], s[1]); });
      x.fillStyle = g; x.fillRect(0, 0, 256, 256);
      for(var i = 0; i < 260; i++){
        var a = rnd()*Math.PI*2, r0 = 26 + rnd()*24, r1 = 70 + rnd()*45;
        x.strokeStyle = 'rgba(' + (210 + rnd()*45 | 0) + ',' + (150 + rnd()*60 | 0) + ',70,' + (0.12 + rnd()*0.25) + ')'; x.lineWidth = 1 + rnd()*1.6;
        x.beginPath(); x.moveTo(128 + Math.cos(a)*r0, 128 + Math.sin(a)*r0); x.lineTo(128 + Math.cos(a)*r1, 128 + Math.sin(a)*r1); x.stroke();
      } }, 0, true);
    return TX;
  }
  function planarUV(g, R){
    var p = g.attributes.position, uv = g.attributes.uv;
    for(var i = 0; i < p.count; i++) uv.setXY(i, p.getX(i)/(2*R) + 0.5, p.getZ(i)/(2*R) + 0.5);
    uv.needsUpdate = true; return g;
  }
  function std(c, r, o){ var m = new THREE.MeshStandardMaterial({color:col(c), roughness:r}); if(o) for(var k in o) m[k] = o[k]; return m; }
  function phys(c, r, o){ var m = new THREE.MeshPhysicalMaterial({color:col(c), roughness:r}); if(o) for(var k in o) m[k] = o[k]; return m; }
  function add(par, geo, mat, p, s, r, noShadow){
    var m = new THREE.Mesh(geo, mat);
    if(p) m.position.set(p[0], p[1], p[2]); if(s) m.scale.set(s[0], s[1], s[2]); if(r) m.rotation.set(r[0], r[1], r[2]);
    m.castShadow = !noShadow; par.add(m); return m;
  }
  function SPH(r, a, b){ return new THREE.SphereGeometry(r, a || 32, b || 24); }

  /* ---------------- head shape (design units: the skull is about 2 wide) */
  var SY = 1.2, JW = [[0,.99],[-.25,.925],[-.5,.825],[-.67,.745],[-.81,.56],[-.93,.33],[-1,.14]];
  function ga(y, c, w){ return Math.exp(-(((y - c)/w)*((y - c)/w))); }
  function fx(y){
    if(y >= 0) return 1 + 0.03*ga(y, -0.08, 0.12);
    var i = 0; while(i < JW.length - 2 && y < JW[i+1][0]) i++;
    var y0 = JW[i][0], w0 = JW[i][1], y1 = JW[i+1][0], w1 = JW[i+1][1], t = (y - y0)/(y1 - y0);
    return (w0 + (w1 - w0)*t)/Math.max(0.05, Math.sqrt(1 - y*y)) + 0.03*ga(y, -0.08, 0.12);
  }
  function fzF(y){ return 1 + 0.07*ga(y, -0.88, 0.09) - 0.035*ga(y, -0.45, 0.15); }
  function fzB(y){ return y < 0 ? 1 - 0.28*Math.pow(-y, 1.5) : 1; }
  function surf(X, Y){ var y = Y < 0 ? Y/SY : Y, x = X/fx(y); return Math.sqrt(Math.max(0, 1 - x*x - y*y))*fzF(y); }
  var HS = [0.7, 0.79, 0.78];                          /* the head group's own scale on the page */

  function head(parent, k, skin){
    var T = textures(), D = {};
    var hair = phys(0x1C120C, 0.5, {bumpMap:T.strands, bumpScale:0.0025, map:T.strands, clearcoat:0.12, clearcoatRoughness:0.4});
    var eyeW = phys(0xFBF5EE, 0.25, {clearcoat:1, clearcoatRoughness:0.04}), irisM = std(0xffffff, 0.35, {map:T.iris});
    var corneaM = phys(0xffffff, 0, {transparent:true, opacity:0.1, clearcoat:1, clearcoatRoughness:0, depthWrite:false});
    var inner = std(0xA86A4C, 0.6), nostril = std(0x5A2418, 0.9), black = std(0x0c0c0c, 0.15);
    var cheekM = std(0xFF6F86, 0.7, {transparent:true, opacity:0.1, depthWrite:false});
    var mouthM = new THREE.MeshBasicMaterial({color:col(0x4A1018), side:THREE.DoubleSide});
    var teethM = std(0xFBF8F2, 0.35, {side:THREE.DoubleSide}), tongueM = std(0xD85A68, 0.5, {side:THREE.DoubleSide});
    var lipM = phys(0xC8796A, 0.38, {clearcoat:0.3, clearcoatRoughness:0.3, side:THREE.DoubleSide});
    var hiM = new THREE.MeshBasicMaterial({color:0xffffff});
    skin.bumpMap = T.pores; skin.bumpScale = 0.0005;

    var h = new THREE.Group(); h.scale.set(HS[0]*k, HS[1]*k, HS[2]*k); parent.add(h); D.h = h;
    var headGeo = SPH(1, 72, 56), p = headGeo.attributes.position, i;
    for(i = 0; i < p.count; i++){ var x = p.getX(i), y = p.getY(i), z = p.getZ(i);
      p.setXYZ(i, x*fx(y), y < 0 ? y*SY : y, z*(z > 0 ? fzF(y) : fzB(y))); }
    headGeo.computeVertexNormals();
    add(h, headGeo, skin);
    /* stubble: a thin shell over the jaw, chin and upper lip, faded in by vertex alpha */
    var g = headGeo.clone(), gp = g.attributes.position, c = [];
    for(i = 0; i < gp.count; i++){
      var X = gp.getX(i), Y = gp.getY(i), Z = gp.getZ(i), zn = Math.max(0, Math.min(1, Z/0.95));
      var top = -0.36 + 0.3*Math.pow(1 - zn, 3), a = Math.max(0, Math.min(1, (top - Y)/0.09))*(Z > -0.35 ? 1 : 0)*(0.85 + 0.15*rnd());
      c.push(0.14, 0.1, 0.075, 0);   /* stubble off: it read as a differently coloured lower face */ gp.setXYZ(i, X*1.004, Y*1.004, Z*1.004);
    }
    g.setAttribute('color', new THREE.Float32BufferAttribute(c, 4));
    add(h, g, new THREE.MeshStandardMaterial({vertexColors:true, transparent:true, roughness:1, depthWrite:false}), null, null, null, true);

    [1, -1].forEach(function(s){                       /* ears, nose wings, nostrils */
      add(h, SPH(0.5), skin, [s*0.95, -0.08, -0.06], [0.2, 0.36, 0.18]);
      add(h, SPH(1, 20, 14), inner, [s*1.03, -0.08, -0.03], [0.04, 0.2, 0.1]);
      add(h, SPH(0.06, 20, 14), skin, [s*0.075, -0.2, surf(0.075, -0.2) + 0.015], [1, 0.8, 0.85]);
      add(h, SPH(1, 12, 8), nostril, [s*0.042, -0.238, surf(0.042, -0.238) + 0.05], [0.026, 0.012, 0.02]);
    });

    /* hair: a cap plus tapered clumps */
    var hairG = new THREE.Group(); h.add(hairG);
    var capM = hair.clone(); capM.side = THREE.DoubleSide; capM.clearcoat = 0; capM.roughness = 0.75;
    add(h, new THREE.SphereGeometry(1.045, 48, 24, 0, Math.PI*2, 0, 1.5), capM, null, null, [-0.6, 0, 0]);
    function sp(th, ph, r){ return V(r*Math.sin(th)*Math.sin(ph), r*Math.cos(th), r*Math.sin(th)*Math.cos(ph)); }
    var tv = new THREE.Vector3();
    function tuft(par, th0, ph0, th1, ph1, lift, flick, r0, P0){
      var pts = P0 || [0, 0.33, 0.66, 1].map(function(t){ return sp(th0 + (th1 - th0)*t, ph0 + (ph1 - ph0)*t, 1.03 + lift*Math.sin(Math.PI*t) + (t === 1 ? flick : 0)); });
      var cv = new THREE.CatmullRomCurve3(pts), seg = 18, rs = 8, tg = new THREE.TubeGeometry(cv, seg, 1, rs, false), P = tg.attributes.position;
      for(var i = 0; i <= seg; i++){
        var t = i/seg, ctr = cv.getPointAt(t), r = r0*(Math.pow(1 - t, 0.75)*0.9 + 0.06);
        for(var j = 0; j <= rs; j++){ var kk = i*(rs + 1) + j; tv.fromBufferAttribute(P, kk).sub(ctr).multiplyScalar(r).add(ctr); P.setXYZ(kk, tv.x, tv.y, tv.z); }
      }
      tg.computeVertexNormals(); add(par, tg, hair);
    }
    for(i = 0; i < 14; i++){ var ph = -0.85 + i*0.13 + rnd()*0.03, hh = 1.2 + 0.06*rnd() - 0.12*Math.abs(ph);
      tuft(hairG, 0, 0, 0, 0, 0, 0, 0.15 + rnd()*0.03, [sp(0.95, ph, 1.02), sp(0.8, ph*0.95, hh), sp(0.52, ph*0.75 + 0.08, hh - 0.02), sp(0.25, ph*0.45 + 0.15, 1.12), sp(0.05, ph*0.2 + 0.2, 1.06)]); }
    for(i = 0; i < 6; i++){ var p2 = -0.4 + i*0.17; tuft(hairG, 0, 0, 0, 0, 0, 0, 0.11, [sp(0.9, p2, 1.02), sp(0.78, p2, 1.27), sp(0.62, p2 + 0.15, 1.3), sp(0.5, p2 + 0.35, 1.24)]); }
    for(i = 0; i < 12; i++){ var p3 = rnd()*Math.PI*2; tuft(h, 0.12 + rnd()*0.15, p3, 0.45 + rnd()*0.15, p3 + 0.3*(rnd() - 0.5), 0.07 + rnd()*0.04, 0.04 + rnd()*0.03, 0.12); }
    [1, -1].forEach(function(s){ for(var i = 0; i < 7; i++){ var p4 = s*(0.95 + i*0.27); tuft(h, 0.45, p4, 1.38 + rnd()*0.06, p4 + s*0.1, 0.02, 0, 0.085); } });
    for(i = 0; i < 7; i++){ var p5 = Math.PI - 0.9 + i*0.3; tuft(h, 0.6, p5, 1.95 + rnd()*0.1, p5 + (rnd() - 0.5)*0.2, 0.07, 0.02, 0.14); }

    /* nose bridge and tip, cheeks */
    add(h, capGeo(0.052, 0.2, 6, 14), skin, [0, -0.02, surf(0, -0.02) + 0.005], [0.85, 1, 1], [-0.3, 0, 0]);
    add(h, SPH(0.082, 24, 16), skin, [0, -0.17, surf(0, -0.17) + 0.07], [1, 0.9, 0.9]);
    D.cheekM = cheekM;
    D.cheeks = [1, -1].map(function(s){ return add(h, SPH(0.17), cheekM, [s*0.5, -0.26, surf(0.5, -0.26) - 0.05], [1, 0.7, 0.4], null, true); });

    D.eyes = []; D.brows = [];
    [1, -1].forEach(function(s){
      var eG = new THREE.Group(); eG.position.set(s*0.31, 0.1, surf(0.31, 0.1) - 0.088); eG.scale.setScalar(0.8); h.add(eG);
      add(eG, SPH(0.21), eyeW, null, null, null, true);
      var look = new THREE.Group(); eG.add(look);
      add(look, planarUV(new THREE.SphereGeometry(0.213, 40, 14, 0, Math.PI*2, 0, 0.55), 0.213*Math.sin(0.55)), irisM, null, null, [Math.PI/2, 0, 0], true);
      add(look, new THREE.SphereGeometry(0.224, 40, 14, 0, Math.PI*2, 0, 0.62), corneaM, null, null, [Math.PI/2, 0, 0], true);
      var pupil = add(look, new THREE.SphereGeometry(0.216, 24, 8, 0, Math.PI*2, 0, 0.27), black, null, null, [Math.PI/2, 0, 0], true);
      add(eG, SPH(0.042, 12, 8), hiM, [-0.06, 0.08, 0.19], null, null, true);
      add(eG, SPH(0.018, 8, 6), hiM, [0.05, -0.03, 0.205], null, null, true);
      var lidG = new THREE.Group(); eG.add(lidG);
      var up = add(lidG, new THREE.SphereGeometry(0.228, 32, 16, 0, Math.PI*2, 0, Math.PI/2 + 0.12), skin, null, null, null, true);
      var lo = add(lidG, new THREE.SphereGeometry(0.226, 32, 16, 0, Math.PI*2, Math.PI/2 + 0.1, Math.PI/2 - 0.1), skin, null, null, null, true);
      add(up, new THREE.TorusGeometry(0.229, 0.012, 6, 40, Math.PI), hair, [0, -0.027, 0], null, [Math.PI/2, 0, 0], true);
      add(lo, new THREE.TorusGeometry(0.224, 0.006, 5, 40, Math.PI), hair, [0, -0.022, 0], null, [Math.PI/2, 0, 0], true);
      D.eyes.push({s:s, look:look, pupil:pupil, lidG:lidG, up:up, lo:lo});
      var bG = new THREE.Group(); bG.position.set(s*0.31, 0.37, surf(0.31, 0.37) + 0.02); bG.rotation.y = s*0.35; h.add(bG);
      add(bG, new THREE.TorusGeometry(0.42, 0.042, 8, 28, 0.55), hair, [0, -0.41, 0], [1, 1, 0.6], [0, 0, Math.PI/2 - 0.3], true);
      D.brows.push({s:s, g:bG});
    });
    D.mouth = {};
    var mm = {in_:mouthM, lip:lipM, ulip:lipM, tu:teethM, tl:teethM, tg:tongueM};
    for(var key in mm){ D.mouth[key] = new THREE.Mesh(new THREE.BufferGeometry(), mm[key]); h.add(D.mouth[key]); }
    D.mouth.tg.renderOrder = 1; D.mouth.tu.renderOrder = 2; D.mouth.tl.renderOrder = 2;
    D.skin = skin; D.skinBase = skin.color.clone();
    /* the face surface in the app's head units, for tears, sweat and blush placed by chars.js */
    D.faceZ = function(x, y){ return surf(x/(HS[0]*k), y/(HS[1]*k))*HS[2]*k; };
    D.eyeX = 0.31*HS[0]*k; D.eyeY = 0.1*HS[1]*k;
    return D;
  }

  /* ---------------- mouth: lips, inner mouth, teeth and tongue rebuilt from 19 face numbers */
  var MY = -0.66;
  function bz(a, b, c, d, t){ var m = 1 - t; return m*m*m*a + 3*m*m*t*b + 3*m*t*t*c + t*t*t*d; }
  function setShape(mesh, pts, zoff){
    mesh.geometry.dispose();
    if(pts.length < 3){ mesh.geometry = new THREE.BufferGeometry(); return; }
    var g = new THREE.ShapeGeometry(new THREE.Shape(pts.map(function(p){ return new THREE.Vector2(p[0], p[1]); })));
    var P = g.attributes.position;
    for(var i = 0; i < P.count; i++){ var x = P.getX(i), y = P.getY(i) + MY; P.setXYZ(i, x, y, surf(x, y) + zoff); }
    mesh.geometry = g;
  }
  function buildMouth(mouth, p){
    var w = p.mw*1.55, cL = p.ms*0.07 + p.mk*0.045, cR = p.ms*0.07 - p.mk*0.045, avg = (cL + cR)/2;
    var uM = -p.ms*0.015 + p.mo*0.03 + 0.008;
    var lM = uM - 0.022 - p.mo*0.28 - Math.max(0, p.ms)*0.05*Math.min(1, p.mo*3 + 0.3);
    var Cu = (uM - 0.25*avg)/0.75, Cl = (lM - 0.25*avg)/0.75, N = 20, up = [], lo = [], i;
    for(i = 0; i <= N; i++){ var t = i/N, x = bz(-w, -w*0.85, w*0.85, w, t); up.push([x, bz(cR, Cu, Cu, cL, t)]); lo.push([x, bz(cR, Cl, Cl, cL, t)]); }
    setShape(mouth.in_, up.concat(lo.slice(1, -1).reverse()), 0.004);
    function sn(i){ return Math.sin(Math.PI*i/N); }
    setShape(mouth.lip, lo.map(function(q){ return [q[0], q[1] - 0.001]; }).concat(lo.map(function(q, i){ return [q[0], q[1] - 0.004 - 0.034*Math.pow(sn(i), 0.8)]; }).reverse()), 0.0035);
    setShape(mouth.ulip, up.map(function(q){ return [q[0], q[1] + 0.001]; }).concat(up.map(function(q, i){ return [q[0], q[1] + 0.003 + 0.024*Math.pow(sn(i), 0.6) - 0.007*Math.exp(-Math.pow((i - N/2)/1.6, 2))]; }).reverse()), 0.0035);
    function gap(i){ return up[i][1] - lo[i][1]; }
    var gm = gap(N/2), top, bot, th;
    if(p.tu > 0.02 && gm > 0.012){ top = []; bot = [];
      for(i = 2; i <= N - 2; i++){ th = Math.min(p.tu*0.055, gap(i)*0.5); top.push([up[i][0], up[i][1] - 0.003]); bot.push([up[i][0], up[i][1] - 0.003 - th]); }
      setShape(mouth.tu, top.concat(bot.reverse()), 0.009); } else setShape(mouth.tu, [], 0);
    if(p.tl > 0.02 && gm > 0.012){ top = []; bot = [];
      for(i = 3; i <= N - 3; i++){ th = Math.min(p.tl*0.04, gap(i)*0.4); bot.push([lo[i][0], lo[i][1] + 0.003]); top.push([lo[i][0], lo[i][1] + 0.003 + th]); }
      setShape(mouth.tl, bot.concat(top.reverse()), 0.009); } else setShape(mouth.tl, [], 0);
    if(gm > 0.06){ var rx = w*0.5, ry = gm*0.28, cy = lM + ry + 0.006, pts = [];
      for(i = 0; i < 24; i++){ var a = i/24*Math.PI*2; pts.push([Math.cos(a)*rx, cy + Math.sin(a)*ry]); }
      setShape(mouth.tg, pts, 0.007); } else setShape(mouth.tg, [], 0);
  }

  /* ---------------- expressions (from the design), and which one each app mood uses */
  var N0 = {bLy:0,bRy:0,bLt:0,bRt:0,uL:.4,uR:.4,lL:.24,lR:.24,pup:1,mw:.13,ms:.2,mk:0,mo:0,tu:0,tl:0,chk:.15,red:0,hp:0,hr:0};
  function X(o){ var r = {}, k; for(k in N0) r[k] = N0[k]; for(k in o) r[k] = o[k]; return r; }
  var EX = {
    neutral:X({}),
    happy:X({bLy:.3,bRy:.3,bLt:.1,bRt:.1,uL:.12,uR:.12,lL:.4,lR:.4,pup:1.05,mw:.19,ms:.85,mo:.3,tu:1,chk:.85,hr:.06}),
    laugh:X({bLy:.45,bRy:.45,bLt:.25,bRt:.25,uL:.82,uR:.82,lL:.75,lR:.75,mw:.21,ms:.95,mo:.95,tu:1,tl:.6,chk:1,hp:-.2}),
    surprised:X({bLy:1,bRy:1,bLt:.15,bRt:.15,uL:-.25,uR:-.25,lL:0,lR:0,pup:.62,mw:.085,ms:0,mo:.9,tu:.3,chk:.1,hp:-.08}),
    angry:X({bLy:-.7,bRy:-.7,bLt:-1,bRt:-1,uL:.42,uR:.42,lL:.35,lR:.35,pup:.8,mw:.16,ms:-.45,mo:.35,tu:1,tl:1,chk:0,red:1,hp:.12}),
    sad:X({bLy:.15,bRy:.15,bLt:1,bRt:1,uL:.5,uR:.5,lL:.12,lR:.12,pup:1.12,mw:.12,ms:-.75,mo:.04,chk:0,hp:.22,hr:-.08}),
    confused:X({bLy:.8,bRy:-.35,bLt:.2,bRt:-.4,uL:.2,uR:.38,lL:.15,lR:.28,mw:.11,ms:-.2,mk:.5,mo:.05,hr:.16}),
    smug:X({bLy:.55,bRy:-.15,bLt:-.2,bRt:-.2,uL:.55,uR:.55,lL:.35,lR:.35,mw:.15,ms:.4,mk:.7,chk:.4,hp:-.06,hr:-.1}),
    wink:X({bLy:.2,bRy:.45,uL:1.05,uR:.1,lL:.5,lR:.3,mw:.18,ms:.75,mk:.4,mo:.15,tu:1,chk:.7,hr:.1}),
    disgust:X({bLy:-.4,bRy:-.1,bLt:-.5,bRt:.2,uL:.45,uR:.3,lL:.55,lR:.4,mw:.14,ms:-.35,mk:-.6,mo:.12,tu:.8,hp:.05,hr:-.1}),
    meh:X({bLy:.6,bRy:.6,bLt:.3,bRt:.3,uL:.3,uR:.3,lL:.1,lR:.1,mw:.14,ms:-.3,mk:.2,mo:.02,hr:.1}),
    worried:X({bLy:.35,bRy:.35,bLt:.9,bRt:.9,uL:.2,uR:.2,lL:.15,lR:.15,pup:.9,mw:.12,ms:-.4,mo:.06,tu:.3,chk:.05,hp:.08}),
    shy:X({bLy:.3,bRy:.3,bLt:.35,bRt:.35,uL:.3,uR:.3,lL:.4,lR:.4,pup:1.05,mw:.15,ms:.6,mk:.2,mo:0,tu:0,chk:.7,hr:.08}),   /* embarrassed: a closed-lip shy smile */
    think:X({bLy:.7,bRy:-.2,bLt:.1,bRt:-.2,uL:.25,uR:.3,lL:.2,lR:.2,mw:.1,ms:-.1,mk:-.6})
  };
  var MOOD = {happy:'happy', neutral:'neutral', sad:'sad', surprised:'surprised', laughing:'laugh', sleepy:'meh',
    worried:'worried', scared:'surprised', crying:'sad', embarrassed:'shy', confused:'confused', in_love:'happy',
    thinking:'think', disgusted:'disgust', excited:'happy', proud:'smug', bored:'meh', angry:'angry', wink:'wink', smug:'smug'};

  function face(D, mood, cur, blinkMul, t){
    var T = EX[MOOD[mood] || 'neutral'], pe = {}, k;
    for(k in T) pe[k] = T[k];
    /* mouth: the expression's own opening, plus speech from the timeline */
    var talk = Math.max(0, cur.mouthOpen - ((MOOD[mood] === 'surprised' || mood === 'laughing') ? 0 : 0));
    if(mood === 'laughing') talk = 0;
    pe.mo = Math.max(T.mo*(talk > 0.05 ? 0.4 : 1), Math.min(1, talk*1.15));
    if(talk > 0.05){ pe.mw = T.mw*(1 - talk*0.1); pe.tu = Math.max(T.tu, 0.6); }
    if(mood === 'laughing'){ pe.mo = 0.6 + 0.35*Math.abs(Math.sin(t*11)); }
    buildMouth(D.mouth, pe);
    /* lids: the expression, the mood's sleepiness and the blink */
    var shut = cur.eyeOpen < 0.9 ? Math.min(1, (0.9 - cur.eyeOpen)/0.8) : 0, blink = Math.min(1, (1 - blinkMul)/0.88);
    var ex = 0.18*Math.sin(t*0.7) + 0.08*Math.sin(t*1.9), ey = 0.05*Math.sin(t*0.53);
    D.eyes.forEach(function(E){
      var l = E.s > 0;
      E.look.rotation.set(-ey*0.38, ex*0.5, 0); E.pupil.scale.set(pe.pup, 1, pe.pup);
      var u = Math.min(1.05, Math.max(-0.3, (l ? pe.uL : pe.uR) - ey*0.18));
      u = u + (1.0 - u)*shut;
      var lw = l ? pe.lL : pe.lR, bt = l ? pe.bLt : pe.bRt;
      E.up.rotation.x = -1.15 + 1.43*Math.max(u, blink);
      E.lo.rotation.x = 0.95 - 1.07*Math.max(lw, blink*0.35);
      E.lidG.rotation.z = -E.s*bt*0.22;
    });
    D.brows.forEach(function(B){
      var l = B.s > 0, by = l ? pe.bLy : pe.bRy, bt = l ? pe.bLt : pe.bRt;
      B.g.position.y = 0.34 + by*0.08 + talk*0.015; B.g.position.x = B.s*(0.31 - Math.max(0, -bt)*0.03); B.g.rotation.z = -B.s*bt*0.45;
    });
    D.cheekM.opacity = 0.03 + pe.chk*0.22; D.cheeks.forEach(function(c){ c.position.y = -0.26 + pe.chk*0.04; });
    D.skin.color.copy(D.skinBase).lerp(col(0xE0503C), pe.red*0.32);
    return {hp:pe.hp, hr:pe.hr};
  }

  /* ---------------- hands: palm faces local +z, thumb on local +x*s, fingers run down -y */
  var FING = [[.072,.17,.09],[.024,.19,.025],[-.024,.18,-.035],[-.068,.145,-.1]];
  var HP = {relax:{c:[.25,.28,.36,.44,.52],sp:.6,ext:0}, open:{c:[0,0,0,0,0],sp:1.15,ext:.25}, flat:{c:[.08,.03,.03,.04,.05],sp:.15,ext:0},
    fist:{c:[.85,1,1,1,1],sp:0,ext:0}, point:{c:[.85,0,1,1,1],sp:.2,ext:0}, thumb:{c:[0,1,1,1,1],sp:0,ext:.8}, cup:{c:[.2,.32,.4,.46,.52],sp:.45,ext:0},
    grip:{c:[.55,.75,.8,.85,.9],sp:.1,ext:0}};
  function hand(par, s, y, k, skin){
    var nail = std(0xF6D2C4, 0.25);
    var root = new THREE.Group(); root.position.y = y; root.rotation.y = -s*Math.PI/2; par.add(root);
    var hd = new THREE.Group(); hd.scale.setScalar(1.2*k); root.add(hd);
    add(hd, SPH(1, 28, 20), skin, [0, -0.1, 0], [0.125, 0.13, 0.058]);
    add(hd, SPH(1, 16, 12), skin, [0, 0, 0], [0.085, 0.06, 0.065]);
    add(hd, SPH(1, 16, 12), skin, [s*0.07, -0.085, 0.02], [0.055, 0.075, 0.05]);
    var fingers = FING.map(function(f, i){
      var base = new THREE.Group(); base.position.set(s*f[0], -0.205, 0); hd.add(base);
      var L = [f[1]*0.45, f[1]*0.32, f[1]*0.24], rad = i === 3 ? 0.025 : 0.029, segs = [], par2 = base;
      L.forEach(function(l, j){
        var g = new THREE.Group(); g.position.y = j ? -L[j-1] : 0; par2.add(g);
        add(g, capGeo(rad*(1 - j*0.09), l, 4, 10), skin, [0, -l/2, 0]);
        if(j === 0) add(g, SPH(1, 10, 8), skin, [0, 0, -rad*0.3], [rad*1.15, rad*1.1, rad*1.05]);
        if(j === 2) add(g, SPH(1, 10, 8), nail, [0, -l*0.7, -rad*0.66], [rad*0.72, rad*1.05, rad*0.3], null, true);
        segs.push(g); par2 = g;
      });
      return segs;
    });
    var tb = new THREE.Group(); tb.position.set(s*0.095, -0.06, 0.035); hd.add(tb);
    var tsegs = [], tp = tb;
    [0.075, 0.06].forEach(function(l, j){
      var g = new THREE.Group(); g.position.y = j ? -0.075 : 0; tp.add(g);
      add(g, capGeo(0.035 - j*0.003, l, 4, 10), skin, [0, -l/2, 0]);
      if(j === 1) add(g, SPH(1, 10, 8), nail, [s*-0.004, -l*0.7, -0.022], [0.026, 0.034, 0.011], null, true);
      tsegs.push(g); tp = g;
    });
    return {s:s, root:root, fingers:fingers, tb:tb, tsegs:tsegs};
  }
  function handPose(H, name, t){
    var hp = HP[name] || HP.relax, s = H.s, rl = hp === HP.relax;
    H.fingers.forEach(function(segs, i){
      var c = hp.c[i+1] + (rl ? 0.06*Math.sin(t*0.7 + i*1.3 + s) : 0);
      segs[0].parent.rotation.z = s*FING[i][2]*hp.sp*1.3;
      segs.forEach(function(g, j){ g.rotation.x = -c*[1.35, 1.6, 1.1][j]; });
    });
    var c0 = hp.c[0];
    H.tb.rotation.set(-0.35 - c0*0.75, 0, s*(0.75 + hp.ext*0.8 - c0*0.45));
    H.tsegs.forEach(function(g, j){ g.rotation.x = -c0*[0.5, 0.9][j]; });
  }

  window.ChintuDesign = {head:head, face:face, hand:hand, handPose:handPose, capGeo:capGeo, col:col};
})();
