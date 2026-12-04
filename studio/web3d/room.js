/* 3D rooms drawn as the wide background picture behind the characters (studio/three_d.py: room()).
   The camera matches the flat composer's world: characters stand on the floor line z = 0, where one metre is
   about 460 picture units, with the floor at y 1690 of 1920. The camera looks level (with a lens shift for the
   floor line), so walls stay upright when the composer pans and zooms across the picture. */
(function(){
  var renderer, canvas;
  function col(c){ return new THREE.Color(c).convertSRGBToLinear(); }
  function mat(c, r, extra){
    var m = new THREE.MeshStandardMaterial({color:col(c), roughness:r == null ? 0.8 : r, metalness:0});
    if(extra) for(var k in extra) m[k] = extra[k];
    return m;
  }
  function box(w, h, d, m, x, y, z, parent){
    var b = new THREE.Mesh(new THREE.BoxGeometry(w, h, d), m);
    b.position.set(x, y, z); b.castShadow = true; b.receiveShadow = true; parent.add(b); return b;
  }
  function cyl(rt, rb, h, m, x, y, z, parent, seg){
    var c = new THREE.Mesh(new THREE.CylinderGeometry(rt, rb, h, seg || 24), m);
    c.position.set(x, y, z); c.castShadow = true; c.receiveShadow = true; parent.add(c); return c;
  }
  function tex(w, h, draw, rep){
    var cv = document.createElement('canvas'); cv.width = w; cv.height = h;
    draw(cv.getContext('2d'), w, h);
    var t = new THREE.CanvasTexture(cv); t.encoding = THREE.sRGBEncoding; t.anisotropy = 8;
    if(rep){ t.wrapS = t.wrapT = THREE.RepeatWrapping; t.repeat.set(rep[0], rep[1]); }
    return t;
  }
  function rnd(seed){ return function(){ seed = (seed*16807) % 2147483647; return (seed - 1)/2147483646; }; }

  /* ------------------------------------------------------------------ textures */
  function floorTex(){
    var R = rnd(7);
    return tex(1024, 1024, function(g, w, h){
      var rows = 8, rh = h/rows;
      for(var r = 0; r < rows; r++){
        var x = -R()*300;
        while(x < w){
          var len = 260 + R()*260, base = 150 + R()*30;
          var gr = g.createLinearGradient(x, 0, x + len, 0);
          gr.addColorStop(0, 'rgb(' + Math.round(base) + ',' + Math.round(base*0.66) + ',' + Math.round(base*0.42) + ')');
          gr.addColorStop(1, 'rgb(' + Math.round(base*0.92) + ',' + Math.round(base*0.6) + ',' + Math.round(base*0.38) + ')');
          g.fillStyle = gr; g.fillRect(x, r*rh, len, rh);
          g.strokeStyle = 'rgba(70,40,20,0.18)'; g.lineWidth = 1;
          for(var k = 0; k < 6; k++){                                         /* wood grain */
            var yy = r*rh + 6 + R()*(rh - 12);
            g.beginPath(); g.moveTo(x, yy);
            g.bezierCurveTo(x + len*0.3, yy + (R() - 0.5)*8, x + len*0.7, yy + (R() - 0.5)*8, x + len, yy);
            g.stroke();
          }
          g.fillStyle = 'rgba(40,22,10,0.55)'; g.fillRect(x, r*rh, 3, rh);
          x += len;
        }
        g.fillStyle = 'rgba(40,22,10,0.5)'; g.fillRect(0, r*rh, w, 3);
      }
    }, [3, 3]);
  }
  function rugTex(){
    return tex(1024, 640, function(g, w, h){
      g.fillStyle = '#8c2f39'; g.fillRect(0, 0, w, h);
      g.strokeStyle = '#e8c27a'; g.lineWidth = 14; g.strokeRect(30, 30, w - 60, h - 60);
      g.strokeStyle = '#1f4e5f'; g.lineWidth = 26; g.strokeRect(70, 70, w - 140, h - 140);
      g.fillStyle = '#e8c27a';
      for(var i = 0; i < 5; i++) for(var j = 0; j < 3; j++){
        var cx = 210 + i*150, cy = 190 + j*130;
        g.beginPath(); g.moveTo(cx, cy - 40); g.lineTo(cx + 40, cy); g.lineTo(cx, cy + 40); g.lineTo(cx - 40, cy); g.closePath(); g.fill();
        g.fillStyle = '#1f4e5f'; g.beginPath(); g.arc(cx, cy, 13, 0, 6.3); g.fill(); g.fillStyle = '#e8c27a';
      }
      g.fillStyle = 'rgba(0,0,0,0.06)';
      for(var k = 0; k < 4000; k++) g.fillRect(Math.random()*w, Math.random()*h, 2, 2);
    });
  }
  function wallTex(){
    return tex(512, 512, function(g, w, h){
      g.fillStyle = '#efe0c8'; g.fillRect(0, 0, w, h);
      for(var k = 0; k < 9000; k++){ g.fillStyle = 'rgba(120,90,50,' + (Math.random()*0.05) + ')'; g.fillRect(Math.random()*w, Math.random()*h, 2, 2); }
    }, [6, 2]);
  }
  function slatTex(){
    return tex(512, 512, function(g, w, h){
      for(var x = 0; x < w; x += 32){
        g.fillStyle = (x/32) % 2 ? '#7a4b2a' : '#6e4224'; g.fillRect(x, 0, 32, h);
        g.fillStyle = 'rgba(0,0,0,0.35)'; g.fillRect(x + 28, 0, 4, h);
      }
    }, [2, 1]);
  }
  function skyTex(night){
    return tex(512, 512, function(g, w, h){
      var gr = g.createLinearGradient(0, 0, 0, h);
      if(night){ gr.addColorStop(0, '#060b22'); gr.addColorStop(0.7, '#14204a'); gr.addColorStop(1, '#2a3566'); }
      else { gr.addColorStop(0, '#1d2b5a'); gr.addColorStop(0.55, '#6a4f8a'); gr.addColorStop(0.85, '#f08a5d'); gr.addColorStop(1, '#f6b26b'); }
      g.fillStyle = gr; g.fillRect(0, 0, w, h);
      g.fillStyle = '#fff6da'; g.beginPath(); g.arc(380, 110, 34, 0, 6.3); g.fill();
      for(var s = 0; s < 40; s++){ g.fillStyle = 'rgba(255,255,255,' + (0.4 + Math.random()*0.6) + ')'; g.fillRect(Math.random()*w, Math.random()*h*0.4, 2, 2); }
      var x = 0, R = rnd(3);
      while(x < w){                                                         /* city skyline with lit windows */
        var bw = 40 + R()*60, bh = 80 + R()*170;
        g.fillStyle = '#20193a'; g.fillRect(x, h - bh, bw, bh);
        for(var wy = h - bh + 10; wy < h - 8; wy += 16) for(var wx = x + 6; wx < x + bw - 8; wx += 13)
          if(R() < 0.45){ g.fillStyle = R() < 0.7 ? '#ffd27a' : '#9fd3ff'; g.fillRect(wx, wy, 6, 8); }
        x += bw + 4;
      }
    });
  }
  function screenTex(){
    return tex(640, 360, function(g, w, h){
      var gr = g.createLinearGradient(0, 0, w, h);
      gr.addColorStop(0, '#2fb7e8'); gr.addColorStop(1, '#7d4ef0');
      g.fillStyle = gr; g.fillRect(0, 0, w, h);
      g.fillStyle = '#ffe066'; g.beginPath(); g.arc(470, 110, 60, 0, 6.3); g.fill();
      g.fillStyle = '#3ad17c'; g.beginPath(); g.moveTo(0, h); g.lineTo(180, 170); g.lineTo(330, h); g.fill();
      g.fillStyle = '#28a865'; g.beginPath(); g.moveTo(200, h); g.lineTo(420, 200); g.lineTo(640, h); g.fill();
      g.fillStyle = 'rgba(255,255,255,0.9)'; g.font = 'bold 44px sans-serif'; g.fillText('LIVE', 28, 62);
      g.fillStyle = '#ff3b3b'; g.beginPath(); g.arc(140, 46, 10, 0, 6.3); g.fill();
    });
  }
  function artTex(kind){
    return tex(256, 320, function(g, w, h){
      if(kind === 0){
        g.fillStyle = '#f4ead5'; g.fillRect(0, 0, w, h);
        g.fillStyle = '#e07a5f'; g.beginPath(); g.arc(90, 120, 60, 0, 6.3); g.fill();
        g.fillStyle = '#3d405b'; g.fillRect(120, 150, 100, 130);
        g.fillStyle = '#81b29a'; g.beginPath(); g.arc(170, 90, 40, 0, 6.3); g.fill();
      } else {
        var gr = g.createLinearGradient(0, 0, 0, h); gr.addColorStop(0, '#f9c784'); gr.addColorStop(1, '#e85d75');
        g.fillStyle = gr; g.fillRect(0, 0, w, h);
        g.fillStyle = '#2b2d42'; g.beginPath(); g.moveTo(0, h); g.lineTo(90, 170); g.lineTo(160, 240); g.lineTo(256, 130); g.lineTo(256, h); g.fill();
        g.fillStyle = '#fff3d6'; g.beginPath(); g.arc(150, 90, 30, 0, 6.3); g.fill();
      }
    });
  }

  /* ------------------------------------------------------------------ the room */
  var D = 6.0, HC = 1.587;              /* camera distance from the floor line, camera height */
  var BACK = -2.7, HALF = 3.8, CEIL = 2.95;

  function plant(parent, x, z, s, y){
    var root = new THREE.Group(); root.position.y = y || 0; parent.add(root); parent = root;
    var pot = mat(0xc8643c, 0.7), leaf = mat(0x2f8f4e, 0.6), leaf2 = mat(0x3fa860, 0.6);
    cyl(0.2*s, 0.15*s, 0.38*s, pot, x, 0.19*s, z, parent);
    cyl(0.205*s, 0.205*s, 0.05*s, mat(0xa94f2c, 0.7), x, 0.37*s, z, parent);
    var R = rnd(Math.round(x*100) + 11);
    for(var i = 0; i < 14; i++){
      var a = i/14*Math.PI*2 + R(), tilt = 0.35 + R()*0.6, len = (0.55 + R()*0.5)*s;
      var lf = new THREE.Mesh(new THREE.SphereGeometry(0.09*s, 12, 8), i % 2 ? leaf : leaf2);
      lf.scale.set(1, len/0.18/s, 0.35);
      var g = new THREE.Group(); g.position.set(x, 0.38*s, z); g.rotation.set(Math.sin(a)*tilt, 0, -Math.cos(a)*tilt);
      lf.position.y = len*0.5; lf.castShadow = true; g.add(lf); parent.add(g);
    }
    return root;
  }

  function build(scene, opts){
    var night = opts.night;
    /* floor, walls, ceiling */
    var floor = new THREE.Mesh(new THREE.PlaneGeometry(HALF*2, 9), mat(0xffffff, 0.55, {map: floorTex()}));
    floor.rotation.x = -Math.PI/2; floor.position.set(0, 0, BACK + 4.5); floor.receiveShadow = true; scene.add(floor);
    var wallM = mat(0xffffff, 0.92, {map: wallTex()});
    var back = new THREE.Mesh(new THREE.PlaneGeometry(HALF*2, CEIL), wallM);
    back.position.set(0, CEIL/2, BACK); back.receiveShadow = true; scene.add(back);
    [-1, 1].forEach(function(s){
      var side = new THREE.Mesh(new THREE.PlaneGeometry(9, CEIL), wallM);
      side.rotation.y = -s*Math.PI/2; side.position.set(s*HALF, CEIL/2, BACK + 4.5); side.receiveShadow = true; scene.add(side);
      box(0.03, 0.12, 9, mat(0xf7f3ea, 0.5), s*(HALF - 0.015), 0.06, BACK + 4.5, scene);
    });
    var ceil = new THREE.Mesh(new THREE.PlaneGeometry(HALF*2, 9), mat(0xf6efe2, 0.95, {emissive: col(night ? 0x1c1914 : 0x6e6352)}));
    ceil.rotation.x = Math.PI/2; ceil.position.set(0, CEIL, BACK + 4.5); scene.add(ceil);
    box(HALF*2, 0.12, 0.03, mat(0xf7f3ea, 0.5), 0, 0.06, BACK + 0.015, scene);            /* skirting */
    box(HALF*2, 0.08, 0.06, mat(0xf7f3ea, 0.5), 0, CEIL - 0.04, BACK + 0.03, scene);       /* cornice */

    /* wooden slat panel behind the TV */
    var slat = new THREE.Mesh(new THREE.PlaneGeometry(2.4, CEIL - 0.12), mat(0xffffff, 0.6, {map: slatTex()}));
    slat.position.set(0.3, (CEIL - 0.12)/2 + 0.12, BACK + 0.02); slat.receiveShadow = true; scene.add(slat);

    /* TV unit and TV */
    var wood = mat(0x8a5a36, 0.55), dark = mat(0x2b2422, 0.4), white = mat(0xf2efe8, 0.5);
    box(2.0, 0.45, 0.45, white, 0.3, 0.3, BACK + 0.25, scene);
    box(2.0, 0.04, 0.47, wood, 0.3, 0.545, BACK + 0.25, scene);
    [-0.5, 0, 0.5].forEach(function(dx){ box(0.6, 0.36, 0.01, mat(0xe6e1d6, 0.5), 0.3 + dx*1.3, 0.3, BACK + 0.48, scene); });
    [-0.85, 0.85].forEach(function(dx){ cyl(0.02, 0.02, 0.08, dark, 0.3 + dx, 0.04, BACK + 0.35, scene, 8); });
    box(1.36, 0.8, 0.05, dark, 0.3, 1.45, BACK + 0.06, scene);
    var scr = new THREE.Mesh(new THREE.PlaneGeometry(1.28, 0.72), new THREE.MeshBasicMaterial({map: screenTex()}));
    scr.position.set(0.3, 1.45, BACK + 0.088); scene.add(scr);
    var tvGlow = new THREE.PointLight(0x7fb0ff, night ? 0.6 : 0.25, 3.5); tvGlow.position.set(0.3, 1.45, BACK + 0.6); scene.add(tvGlow);
    /* decor on the unit: speaker, small plant, books */
    box(0.14, 0.32, 0.14, dark, -0.45, 0.72, BACK + 0.25, scene);
    cyl(0.07, 0.06, 0.14, mat(0xe9e4da, 0.5), 1.05, 0.64, BACK + 0.25, scene);
    var sp = new THREE.Mesh(new THREE.SphereGeometry(0.12, 14, 10), mat(0x3fa860, 0.6)); sp.position.set(1.05, 0.8, BACK + 0.25); sp.castShadow = true; scene.add(sp);
    [0x2a9d8f, 0xe9c46a, 0xe76f51].forEach(function(c, i){ box(0.05, 0.24 - i*0.02, 0.18, mat(c, 0.6), 0.75 + i*0.06, 0.68 - i*0.01, BACK + 0.25, scene); });

    /* window with a dusk city view and curtains */
    var wx = -2.2, wy = 1.55, ww = 1.4, wh = 1.5;
    var sky = new THREE.Mesh(new THREE.PlaneGeometry(ww, wh), new THREE.MeshBasicMaterial({map: skyTex(night)}));
    sky.position.set(wx, wy, BACK + 0.005); scene.add(sky);
    var frameM = mat(0xfaf7f0, 0.4);
    box(ww + 0.12, 0.08, 0.1, frameM, wx, wy + wh/2 + 0.04, BACK + 0.05, scene);
    box(ww + 0.24, 0.07, 0.22, frameM, wx, wy - wh/2 - 0.035, BACK + 0.1, scene);         /* sill */
    [-1, 1].forEach(function(s){ box(0.06, wh + 0.12, 0.1, frameM, wx + s*(ww/2 + 0.03), wy, BACK + 0.05, scene); });
    box(0.04, wh, 0.06, frameM, wx, wy, BACK + 0.04, scene);
    box(ww, 0.04, 0.06, frameM, wx, wy + 0.18, BACK + 0.04, scene);
    cyl(0.018, 0.018, ww + 1.1, mat(0xb08d57, 0.3), wx, wy + wh/2 + 0.2, BACK + 0.16, scene).rotation.z = Math.PI/2;
    var curt = mat(0xd9584f, 0.85); curt.side = THREE.DoubleSide;
    [-1, 1].forEach(function(s){                       /* curtains drawn to the sides, gathered in folds */
      var g = new THREE.PlaneGeometry(0.62, wh + 0.75, 24, 1), p = g.attributes.position;
      for(var i = 0; i < p.count; i++){ var x = p.getX(i); p.setZ(i, 0.045*Math.sin(x*42)); }
      g.computeVertexNormals();
      var c = new THREE.Mesh(g, curt); c.position.set(wx + s*(ww/2 + 0.2), wy - 0.18, BACK + 0.17); c.castShadow = true; c.receiveShadow = true; scene.add(c);
    });
    plant(scene, wx + 0.45, BACK + 0.12, 0.42, wy - wh/2);                                 /* on the sill */

    /* bookshelf */
    var bx = 2.25, shelfM = mat(0xf2efe8, 0.5);
    [-1, 1].forEach(function(s){ box(0.04, 2.1, 0.36, shelfM, bx + s*0.53, 1.05, BACK + 0.2, scene); });
    box(1.1, 2.1, 0.02, mat(0xe2dccf, 0.7), bx, 1.05, BACK + 0.02, scene);
    var R = rnd(5), books = [0xc0392b, 0x2e86ab, 0xf4a261, 0x2a9d8f, 0x6d597a, 0xe9c46a, 0x264653, 0xe76f51, 0x8ab17d];
    for(var sh = 0; sh < 4; sh++){
      var y0 = 0.12 + sh*0.5;
      box(1.02, 0.03, 0.34, wood, bx, y0, BACK + 0.21, scene);
      if(sh === 3) continue;
      var x = bx - 0.46;
      while(x < bx + 0.42){
        var bw = 0.04 + R()*0.04, bh = 0.26 + R()*0.14;
        if(R() < 0.12 && sh === 1){                          /* a little vase instead of books */
          cyl(0.06, 0.05, 0.22, mat(0x5aa9a3, 0.3), x + 0.06, y0 + 0.13, BACK + 0.24, scene); x += 0.16; continue;
        }
        var bk = box(bw, bh, 0.24, mat(books[Math.floor(R()*books.length)], 0.7), x + bw/2, y0 + 0.015 + bh/2, BACK + 0.24, scene);
        if(R() < 0.1) bk.rotation.z = 0.25;
        x += bw + 0.006;
      }
    }
    box(1.1, 0.03, 0.36, wood, bx, 2.1, BACK + 0.2, scene);
    plant(scene, bx + 0.25, BACK + 0.2, 0.32, 2.115);                                        /* small plant on top */

    /* framed pictures and a clock */
    var fr = mat(0x2b2422, 0.5);
    [[3.3, 2.25, 0.36, 0.44, 0], [-0.72, 1.75, 0.42, 0.52, 1]].forEach(function(a){
      box(a[2] + 0.06, a[3] + 0.06, 0.03, fr, a[0], a[1], BACK + 0.02, scene);
      var art = new THREE.Mesh(new THREE.PlaneGeometry(a[2], a[3]), mat(0xffffff, 0.8, {map: artTex(a[4])}));
      art.position.set(a[0], a[1], BACK + 0.037); scene.add(art);
    });
    var clock = cyl(0.2, 0.2, 0.04, mat(0xfaf7f0, 0.4), 0.3, 2.35, BACK + 0.03, scene, 40); clock.rotation.x = Math.PI/2;
    var rim = new THREE.Mesh(new THREE.TorusGeometry(0.2, 0.018, 10, 40), mat(0xb08d57, 0.3)); rim.position.set(0.3, 2.35, BACK + 0.05); scene.add(rim);
    [[0.11, 0.3, 0.018], [0.15, -1.2, 0.012]].forEach(function(h){
      var hand = box(h[2], h[0], 0.01, dark, 0, 0, 0, scene); hand.geometry.translate(0, h[0]/2, 0);
      hand.position.set(0.3, 2.35, BACK + 0.06); hand.rotation.z = h[1];
    });

    /* floor lamp */
    var lx = 3.25, lz = BACK + 0.45, brass = mat(0xb08d57, 0.3, {metalness: 0.6});
    cyl(0.16, 0.18, 0.03, brass, lx, 0.015, lz, scene);
    cyl(0.015, 0.015, 1.55, brass, lx, 0.8, lz, scene, 8);
    var shade = new THREE.Mesh(new THREE.CylinderGeometry(0.17, 0.25, 0.3, 28, 1, true),
                               new THREE.MeshStandardMaterial({color: col(0xfff1d0), emissive: col(0xffd48a), emissiveIntensity: night ? 1.1 : 0.65, side: THREE.DoubleSide, roughness: 0.9}));
    shade.position.set(lx, 1.68, lz); scene.add(shade);
    var lampL = new THREE.PointLight(0xffc477, night ? 1.9 : 1.1, night ? 7 : 5.5, 1.6); lampL.position.set(lx, 1.6, lz + 0.1); scene.add(lampL);
    plant(scene, -3.3, BACK + 0.45, 1.25);                                                  /* tall plant in the corner */

    /* pendant lights */
    [-1.45, 1.35].forEach(function(x){
      cyl(0.004, 0.004, 0.75, dark, x, CEIL - 0.375, -0.9, scene, 6);
      var sh2 = new THREE.Mesh(new THREE.SphereGeometry(0.16, 24, 12, 0, Math.PI*2, 0, Math.PI/2),
                               new THREE.MeshStandardMaterial({color: col(0x2f5d50), roughness: 0.5, side: THREE.DoubleSide}));
      sh2.position.set(x, CEIL - 0.78, -0.9); scene.add(sh2);
      var bulb = new THREE.Mesh(new THREE.SphereGeometry(0.05, 12, 8), new THREE.MeshBasicMaterial({color: col(0xfff2c8)}));
      bulb.position.set(x, CEIL - 0.8, -0.9); scene.add(bulb);
      var pl = new THREE.PointLight(0xffe2b0, night ? 0.95 : 0.55, night ? 6 : 5, 1.5); pl.position.set(x, CEIL - 0.85, -0.9); scene.add(pl);
    });

    /* rug in the middle of the floor */
    var rug = new THREE.Mesh(new THREE.PlaneGeometry(3.4, 2.1), mat(0xffffff, 0.95, {map: rugTex()}));
    rug.rotation.x = -Math.PI/2; rug.position.set(0.1, 0.006, -0.9); rug.receiveShadow = true; scene.add(rug);

    /* a side table with a mug by the corner plant */
    cyl(0.25, 0.25, 0.03, wood, -2.75, 0.55, BACK + 0.9, scene);
    cyl(0.03, 0.03, 0.54, dark, -2.75, 0.27, BACK + 0.9, scene, 8);
    cyl(0.18, 0.2, 0.02, dark, -2.75, 0.01, BACK + 0.9, scene);
    cyl(0.04, 0.035, 0.09, mat(0xf4a261, 0.4), -2.68, 0.61, BACK + 0.88, scene);

    /* light: a warm evening room */
    scene.add(new THREE.HemisphereLight(night ? 0x8090c0 : 0xfff4e0, col(night ? 0x2a2420 : 0x6b5a48), night ? 0.16 : 0.55));
    var sun = new THREE.DirectionalLight(night ? 0x9fb4ff : 0xffe6c4, night ? 0.14 : 0.6);
    sun.position.set(-2.5, 4.5, 3.5); sun.castShadow = true;
    sun.shadow.mapSize.set(4096, 4096); sun.shadow.bias = -0.0008; sun.shadow.radius = 4;
    var sc = sun.shadow.camera; sc.left = -5; sc.right = 5; sc.top = 4; sc.bottom = -3; sc.near = 0.5; sc.far = 15;
    scene.add(sun);
    var fill = new THREE.DirectionalLight(0xc8d8ff, night ? 0.08 : 0.2); fill.position.set(3, 2, 5); scene.add(fill);
  }

  /* render the background picture: o = {w, h, ps, night} -> PNG data URL */
  function room(o){
    if(!renderer){
      canvas = document.createElement('canvas');
      renderer = new THREE.WebGLRenderer({canvas: canvas, antialias: true, preserveDrawingBuffer: true});
      renderer.setPixelRatio(1);
      renderer.outputEncoding = THREE.sRGBEncoding;
      renderer.toneMapping = THREE.ACESFilmicToneMapping; renderer.toneMappingExposure = 1.05;
      renderer.shadowMap.enabled = true; renderer.shadowMap.type = THREE.PCFSoftShadowMap;
      renderer.physicallyCorrectLights = false;
    }
    var scene = new THREE.Scene();
    build(scene, o);
    /* world: picture units u (0..W/ps wide, 0..1920 tall); 1 m at the floor line = M units; floor line at y G */
    var M = o.m || 460, G = o.ground || 1690, PWu = o.w/o.ps, PHu = o.h/o.ps;
    var vh = PHu/M, vw = PWu/M;                                  /* visible size (m) at the floor line */
    var fov = 2*Math.atan(vh/2/D)*180/Math.PI;
    var cam = new THREE.PerspectiveCamera(fov, vw/vh, 0.1, 40);
    /* level camera at the height that puts the floor line at G (lens shift instead of tilting) */
    var shift = (G - PHu/2)/M - HC;                              /* metres the view centre is moved down */
    cam.position.set(0, HC, D); cam.lookAt(0, HC, 0);
    cam.setViewOffset(o.w, o.h, 0, Math.round(shift*M*o.ps), o.w, o.h);
    cam.updateProjectionMatrix();
    renderer.toneMappingExposure = o.night ? 0.62 : 1.05;
    renderer.setSize(o.w, o.h, false);
    renderer.render(scene, cam);
    var url = canvas.toDataURL('image/png');
    scene.traverse(function(n){ if(n.geometry) n.geometry.dispose(); if(n.material){ if(n.material.map) n.material.map.dispose(); n.material.dispose(); } });
    return url;
  }
  window.R3room = room;
})();
