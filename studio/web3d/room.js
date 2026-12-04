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


  /* ------------------------------------------------------------------ the road (an outdoor scene)
     A straight road running away to the horizon from where the characters stand (z 0), footpaths, trees and
     street lamps on both sides, shops on the left, fields and hills on the right, a sky with clouds. */
  function asphaltTex(){
    var R = rnd(17);
    return tex(512, 512, function(g, w, h){
      g.fillStyle = '#5b5d63'; g.fillRect(0, 0, w, h);
      for(var k = 0; k < 26000; k++){ var v = 70 + R()*60; g.fillStyle = 'rgba(' + v + ',' + v + ',' + (v + 6) + ',0.5)'; g.fillRect(R()*w, R()*h, 2, 2); }
      for(var c = 0; c < 6; c++){ g.fillStyle = 'rgba(30,30,34,0.06)'; g.beginPath(); g.ellipse(R()*w, R()*h, 30 + R()*60, 10 + R()*30, R()*3, 0, 6.3); g.fill(); }
    }, [2, 60]);
  }
  function grassTex(dry){
    var R = rnd(23);
    return tex(512, 512, function(g, w, h){
      g.fillStyle = dry ? '#9aa64f' : '#6fa847'; g.fillRect(0, 0, w, h);
      for(var k = 0; k < 30000; k++){
        var a = R(); g.fillStyle = a < 0.5 ? 'rgba(60,120,40,0.35)' : a < 0.8 ? 'rgba(150,190,80,0.35)' : 'rgba(120,100,50,0.25)';
        g.fillRect(R()*w, R()*h, 2, 3);
      }
    }, [80, 80]);
  }
  function paveTex(){
    return tex(256, 256, function(g, w, h){
      g.fillStyle = '#b9b2a6'; g.fillRect(0, 0, w, h);
      g.strokeStyle = 'rgba(80,70,60,0.35)'; g.lineWidth = 3;
      for(var y = 0; y <= h; y += 64){ g.beginPath(); g.moveTo(0, y); g.lineTo(w, y); g.stroke(); }
      for(var r = 0; r < 4; r++) for(var x = (r % 2)*32; x <= w; x += 64){ g.beginPath(); g.moveTo(x, r*64); g.lineTo(x, r*64 + 64); g.stroke(); }
    }, [1, 120]);
  }
  function roadSkyTex(sunset){
    var R = rnd(31);
    return tex(2048, 640, function(g, w, h){
      var gr = g.createLinearGradient(0, 0, 0, h);
      if(sunset){ gr.addColorStop(0, '#2c3e7a'); gr.addColorStop(0.45, '#c86a7c'); gr.addColorStop(0.75, '#f6a25a'); gr.addColorStop(1, '#ffd08a'); }
      else { gr.addColorStop(0, '#3f8fd8'); gr.addColorStop(0.6, '#8cc4ef'); gr.addColorStop(1, '#dbeefa'); }
      g.fillStyle = gr; g.fillRect(0, 0, w, h);
      if(sunset){                                                          /* the setting sun and its glow */
        var sg = g.createRadialGradient(1300, 560, 10, 1300, 560, 260);
        sg.addColorStop(0, 'rgba(255,240,200,1)'); sg.addColorStop(0.15, 'rgba(255,214,140,0.9)'); sg.addColorStop(1, 'rgba(255,170,90,0)');
        g.fillStyle = sg; g.fillRect(0, 0, w, h);
      }
      for(var c = 0; c < 18; c++){                                          /* puffy clouds */
        var cx = R()*w, cy = 40 + R()*330, sz = 24 + R()*34;
        for(var b = 0; b < 7; b++){
          var bx = cx + (b - 3)*sz*0.55, by = cy - Math.sin(b/6*Math.PI)*sz*0.5;
          var cg = g.createRadialGradient(bx, by, 2, bx, by, sz);
          var col = sunset ? '255,210,190' : '255,255,255';
          cg.addColorStop(0, 'rgba(' + col + ',0.95)'); cg.addColorStop(0.6, 'rgba(' + col + ',0.7)'); cg.addColorStop(1, 'rgba(' + col + ',0)');
          g.fillStyle = cg; g.beginPath(); g.arc(bx, by, sz, 0, 6.3); g.fill();
        }
      }
    });
  }
  function shopTex(name, c1, c2){
    return tex(512, 512, function(g, w, h){
      g.fillStyle = c1; g.fillRect(0, 0, w, h);
      g.fillStyle = c2; g.fillRect(0, 60, w, 90);
      g.fillStyle = '#fff'; g.font = 'bold 64px sans-serif'; g.textAlign = 'center'; g.fillText(name, w/2, 128);
      for(var i = 0; i < 8; i++){ g.fillStyle = i % 2 ? c2 : '#fff6e0'; g.fillRect(i*64, 170, 64, 40); }  /* awning stripes */
      g.fillStyle = '#3a3330'; g.fillRect(40, 240, w - 80, 272);                                  /* open shop front */
      g.fillStyle = '#c9a36a'; g.fillRect(40, 400, w - 80, 20);
      var R = rnd(name.length*7);
      for(var k = 0; k < 40; k++){ g.fillStyle = ['#e63946','#f1c40f','#2a9d8f','#f4a261','#8ab17d'][Math.floor(R()*5)]; g.fillRect(60 + R()*(w - 140), 260 + Math.floor(R()*3)*48, 18, 34); }
    });
  }
  function houseTex(c){
    return tex(256, 256, function(g, w, h){
      g.fillStyle = c; g.fillRect(0, 0, w, h);
      g.fillStyle = 'rgba(255,255,255,0.15)'; for(var y = 0; y < h; y += 20) g.fillRect(0, y, w, 2);
      [[40, 50], [150, 50], [40, 150], [150, 150]].forEach(function(p){
        g.fillStyle = '#fdf6e3'; g.fillRect(p[0] - 6, p[1] - 6, 72, 66);
        g.fillStyle = '#5c8fb8'; g.fillRect(p[0], p[1], 60, 54);
        g.fillStyle = '#fdf6e3'; g.fillRect(p[0] + 28, p[1], 4, 54);
      });
    });
  }

  function tree(parent, x, z, s, R, dark){
    var trunk = mat(0x6b4a30, 0.9), leafA = mat(dark ? 0x2f7d3b : 0x3f9a45, 0.85), leafB = mat(dark ? 0x3d8f45 : 0x58b04e, 0.85);
    cyl(0.12*s, 0.18*s, 2.4*s, trunk, x, 1.2*s, z, parent, 8);
    for(var i = 0; i < 6; i++){
      var b = new THREE.Mesh(new THREE.IcosahedronGeometry((0.9 + R()*0.5)*s, 1), i % 2 ? leafA : leafB);
      b.position.set(x + (R() - 0.5)*1.4*s, (2.6 + R()*1.3)*s, z + (R() - 0.5)*1.4*s);
      b.castShadow = true; parent.add(b);
    }
  }
  function lamp(parent, x, z, side){
    var grey = mat(0x55595f, 0.5);
    cyl(0.07, 0.1, 6.5, grey, x, 3.25, z, parent, 10);
    var arm = box(1.6, 0.08, 0.08, grey, x - side*0.8, 6.45, z, parent);
    var head = box(0.5, 0.12, 0.24, mat(0x3a3d42, 0.4), x - side*1.55, 6.36, z, parent);
    var glass = new THREE.Mesh(new THREE.BoxGeometry(0.42, 0.03, 0.18), new THREE.MeshBasicMaterial({color: col(0xfff3cf)}));
    glass.position.set(x - side*1.55, 6.29, z); parent.add(glass);
  }

  function buildRoad(scene, o){
    var sunset = !!o.sunset, FAR = 420;
    var sky = new THREE.Mesh(new THREE.PlaneGeometry(1400, 240), new THREE.MeshBasicMaterial({map: roadSkyTex(sunset), fog: false}));
    sky.position.set(0, 112, -FAR - 60); scene.add(sky);
    scene.fog = new THREE.Fog(sunset ? 0xf0b892 : 0xd6e8f4, 70, FAR + 200);
    /* ground */
    var grass = new THREE.Mesh(new THREE.PlaneGeometry(1200, FAR + 40), mat(0xffffff, 0.95, {map: grassTex(sunset)}));
    grass.rotation.x = -Math.PI/2; grass.position.set(0, -0.02, -FAR/2 + 10); grass.receiveShadow = true; scene.add(grass);
    var RW = 7.0, LEN = FAR + 40;
    var road = new THREE.Mesh(new THREE.PlaneGeometry(RW, LEN), mat(0xffffff, 0.9, {map: asphaltTex()}));
    road.rotation.x = -Math.PI/2; road.position.set(0, 0.0, -LEN/2 + 20); road.receiveShadow = true; scene.add(road);
    var white = mat(0xf4f4ee, 0.6), yellow = mat(0xf2c230, 0.6);
    for(var z = 16; z > -FAR; z -= 6){                                     /* dashed centre line */
      var d = new THREE.Mesh(new THREE.PlaneGeometry(0.16, 3), yellow); d.rotation.x = -Math.PI/2; d.position.set(0, 0.006, z); d.receiveShadow = true; scene.add(d);
    }
    [-1, 1].forEach(function(s){                                           /* edge lines, kerbs, footpaths */
      var e = new THREE.Mesh(new THREE.PlaneGeometry(0.14, LEN), white); e.rotation.x = -Math.PI/2; e.position.set(s*(RW/2 - 0.3), 0.006, -LEN/2 + 20); e.receiveShadow = true; scene.add(e);
      var kerb = new THREE.Mesh(new THREE.BoxGeometry(0.22, 0.16, LEN), mat(0xd9d4c8, 0.6)); kerb.position.set(s*(RW/2 + 0.11), 0.08, -LEN/2 + 20); kerb.receiveShadow = true; scene.add(kerb);
      for(var kz = 16; kz > -60; kz -= 2){ var st = box(0.23, 0.165, 1, mat(0x2b2b2e, 0.6), s*(RW/2 + 0.11), 0.08, kz, scene); }   /* black-white kerb blocks */
      var fp = new THREE.Mesh(new THREE.BoxGeometry(2.6, 0.15, LEN), mat(0xffffff, 0.85, {map: paveTex()}));
      fp.position.set(s*(RW/2 + 0.22 + 1.3), 0.075, -LEN/2 + 20); fp.receiveShadow = true; scene.add(fp);
    });
    var R = rnd(91);
    /* trees and lamps along both sides */
    for(var tz = -6, i = 0; tz > -FAR + 20; tz -= 13 + R()*4, i++){
      tree(scene, -(RW/2 + 4.2 + R()*1.5), tz, 1 + R()*0.35, R, i % 2);
      tree(scene, RW/2 + 4.2 + R()*1.5, tz - 5, 1 + R()*0.35, R, (i + 1) % 2);
    }
    for(var lz = -3, j = 0; lz > -FAR + 20; lz -= 28, j++){ lamp(scene, j % 2 ? 5.2 : -5.2, lz, j % 2 ? 1 : -1); }
    /* shops and houses on the left */
    var shops = [['CHAI', '#f6d365', '#d35400'], ['KIRANA', '#a8e6cf', '#16a085'], ['MOBILE', '#cde3ff', '#2e6fd8'], ['SWEETS', '#ffd1dc', '#c0392b']];
    var bz = -14;
    shops.forEach(function(sh, k){
      var w = 7 + R()*3, h = 4.2 + R()*1.2, x = -(RW/2 + 11);
      var face = mat(0xffffff, 0.8, {map: shopTex(sh[0], sh[1], sh[2])});
      var side = mat(0xe7dccb, 0.85);
      var b = new THREE.Mesh(new THREE.BoxGeometry(5, h, w), [face, side, side, side, side, side]);
      b.position.set(x, h/2, bz - w/2); b.castShadow = b.receiveShadow = true; scene.add(b);
      box(5.4, 0.25, w + 0.3, mat(0x8c8c8c, 0.7), x, h + 0.12, bz - w/2, scene);
      bz -= w + 3 + R()*4;
    });
    for(var hz = bz - 6, n = 0; hz > -FAR + 60 && n < 16; hz -= 16 + R()*10, n++){
      var hw = 7 + R()*4, hh = 6 + R()*7, hc = ['#f2b880', '#c9e4ca', '#f7d9c4', '#b8c0ff', '#ffe5a5'][n % 5];
      var hm = mat(0xffffff, 0.85, {map: houseTex(hc)}), hs = mat(0xe8dfd0, 0.9);
      var hb = new THREE.Mesh(new THREE.BoxGeometry(hw, hh, hw), [hm, hs, hs, hs, hs, hs]);
      hb.position.set(-(RW/2 + 14 + R()*8), hh/2, hz); hb.castShadow = hb.receiveShadow = true; scene.add(hb);
    }
    /* fields and a wooden fence on the right */
    var fm = mat(0x8b6a45, 0.9);
    for(var fz = 4; fz > -120; fz -= 3){ box(0.12, 1.0, 0.12, fm, RW/2 + 2.9, 0.5, fz, scene); }
    box(0.06, 0.08, 124, fm, RW/2 + 2.9, 0.85, -58, scene); box(0.06, 0.08, 124, fm, RW/2 + 2.9, 0.5, -58, scene);
    var crop = mat(sunset ? 0xc9a94a : 0xd8c24a, 0.9);
    for(var row = 0; row < 14; row++){
      var cr = new THREE.Mesh(new THREE.BoxGeometry(1.2, 0.35, 260), crop); cr.position.set(RW/2 + 12 + row*2.6, 0.17, -150); cr.receiveShadow = true; scene.add(cr);
    }
    /* hills and mountains far away (the fog tints them) */
    var hillM = mat(0x5d9a50, 0.95), mtnM = mat(0x7d8fa6, 0.95);
    [[-140, -300, 90, 26], [-40, -340, 110, 30], [80, -320, 100, 34], [190, -300, 120, 24], [-260, -330, 120, 32]].forEach(function(h){
      var m = new THREE.Mesh(new THREE.SphereGeometry(1, 32, 16, 0, Math.PI*2, 0, Math.PI/2), hillM);
      m.scale.set(h[2], h[3], h[2]*0.6); m.position.set(h[0], -1, h[1]); scene.add(m);
    });
    [[-90, -400, 70, 60], [60, -410, 80, 75], [200, -400, 70, 55], [-220, -405, 75, 65]].forEach(function(h){
      var m = new THREE.Mesh(new THREE.ConeGeometry(h[2], h[3], 14), mtnM); m.position.set(h[0], h[3]/2 - 2, h[1]); scene.add(m);
    });
    /* a few things on the footpaths near the camera: a bench, a milestone, a bin */
    box(1.6, 0.06, 0.45, mat(0x9b6b3f, 0.7), -(RW/2 + 1.9), 0.6, -6, scene);
    box(1.6, 0.5, 0.06, mat(0x9b6b3f, 0.7), -(RW/2 + 2.1), 0.9, -6.2, scene);
    [-0.7, 0.7].forEach(function(dx){ box(0.06, 0.45, 0.4, mat(0x3a3d42, 0.5), -(RW/2 + 1.9) + dx, 0.37, -6, scene); });
    var ms = new THREE.Group(); scene.add(ms); ms.position.set(RW/2 + 0.9, 0.15, -9);
    box(0.5, 0.6, 0.22, mat(0xf4f1ea, 0.6), 0, 0.3, 0, ms); box(0.5, 0.2, 0.23, mat(0xe0a21b, 0.6), 0, 0.7, 0, ms);
    cyl(0.25, 0.25, 0.23, mat(0xe0a21b, 0.6), 0, 0.8, 0, ms).rotation.x = Math.PI/2;
    cyl(0.22, 0.2, 0.8, mat(0x2a8f5a, 0.5), RW/2 + 1.6, 0.55, -3.5, scene);
    /* light */
    scene.add(new THREE.HemisphereLight(sunset ? 0xffd2a8 : 0xdcefff, col(sunset ? 0x6a5a3a : 0x5a7a3a), sunset ? 0.55 : 0.75));
    var sun = new THREE.DirectionalLight(sunset ? 0xffb070 : 0xfff2d8, sunset ? 0.9 : 1.05);
    sun.position.set(sunset ? 6 : -8, sunset ? 6 : 14, sunset ? -20 : 6); sun.castShadow = true;
    sun.shadow.mapSize.set(4096, 4096); sun.shadow.bias = -0.0006;
    var sc = sun.shadow.camera; sc.left = -30; sc.right = 30; sc.top = 30; sc.bottom = -40; sc.near = 1; sc.far = 120;
    sun.target.position.set(0, 0, -20); scene.add(sun.target); scene.add(sun);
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
    if(o.scene === 'road') buildRoad(scene, o); else build(scene, o);
    /* world: picture units u (0..W/ps wide, 0..1920 tall); 1 m at the floor line = M units; floor line at y G */
    var M = o.m || 460, G = o.ground || 1690, PWu = o.w/o.ps, PHu = o.h/o.ps;
    var vh = PHu/M, vw = PWu/M;                                  /* visible size (m) at the floor line */
    var fov = 2*Math.atan(vh/2/D)*180/Math.PI;
    var cam = new THREE.PerspectiveCamera(fov, vw/vh, 0.1, o.scene === 'road' ? 900 : 40);
    /* level camera at the height that puts the floor line at G (lens shift instead of tilting) */
    var shift = (G - PHu/2)/M - HC;                              /* metres the view centre is moved down */
    cam.position.set(0, HC, D); cam.lookAt(0, HC, 0);
    cam.setViewOffset(o.w, o.h, 0, Math.round(shift*M*o.ps), o.w, o.h);
    cam.updateProjectionMatrix();
    renderer.toneMappingExposure = o.night ? 0.62 : o.scene === 'road' ? 0.95 : 1.05;
    renderer.setSize(o.w, o.h, false);
    renderer.render(scene, cam);
    var url = canvas.toDataURL('image/png');
    scene.traverse(function(n){
      if(n.geometry) n.geometry.dispose();
      [].concat(n.material || []).forEach(function(m){ if(m.map) m.map.dispose(); m.dispose(); });
    });
    return url;
  }
  window.R3room = room;
})();
