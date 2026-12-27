  // Synthetic inputs only. Keep the public guide's geometry unchanged.
  async function make(spec){
    const {index,value,operation:op,pos}=spec, n=value.length;
    const style=Math.floor(index/3)%4;
    const font=['Liberation Sans','Noto Sans CJK JP','DejaVu Sans','Noto Sans'][style];
    const advance=[16.9,17.1,17.35,17.2][style];
    const height=[21.8,22.3,21.5,22][style];
    const dx=op==='x-left'?-4.8:op==='x-right'?5.2:0;
    const dy=op==='y-up'?-4.5:op==='y-down'?4.5:0;
    const light=op==='dim'?.69:op==='bright'?1.19:1;
    const fade=op==='local-dim'?174:255;
    const holes=op==='missing'?[pos]:op==='two-missing'?[pos,pos+1]:
                op==='blank'?Array.from(value,(_,i)=>i):[];
    function draw(digits){
      const panel=canvas(560,156), p=ctx(panel);
      p.scale(4,4);
      p.fillStyle=background;p.fillRect(0,0,140,39);
      p.font='700 32px "'+font+'",sans-serif';
      p.textBaseline='alphabetic';
      const metrics=p.measureText('0123456789');
      const sx=10*advance/metrics.width;
      const sy=height/(metrics.actualBoundingBoxAscent+metrics.actualBoundingBoxDescent);
      const comma=p.measureText(',').width*sx;
      const left=(140-(n*advance+comma))/2+dx, top=10+dy;
      const at=i=>left+i*advance+(i>=n-3?comma:0);
      function print(text,x){
        p.save();p.translate(x,top);p.scale(sx,sy);
        p.fillStyle='rgb('+[fade,fade,fade].join(',')+')';
        p.fillText(text,0,metrics.actualBoundingBoxAscent);
        p.restore()
      }
      if(op!=='blank')print(',',at(n-3)-comma);
      for(let i=0;i<n;i++)if(!holes.includes(i))print(digits[i],at(i));
      const x=at(pos), a=advance, h=height;
      const loss=[.33,.39,.45][Math.floor(index/3)%3];
      // One removed region at a time, with the rest of the screen untouched.
      p.fillStyle=background;
      if(op==='left')p.fillRect(x,0,a*loss,39);
      if(op==='right')p.fillRect(x+a*(1-loss),0,a*loss,39);
      if(op==='top')p.fillRect(x,0,a,top+h*(loss-.06));
      if(op==='bottom')p.fillRect(x,top+h*(1.06-loss),a,20);
      if(op==='split')p.fillRect(x+a*(.5-loss/4),0,a*loss/2,39);
      if(op==='stripe')p.fillRect(x,top+h*(.5-loss/4),a,h*loss/2);
      return panel
    }
    const panel=draw(value);
    if(holes.length){
      // Two different labels produce exactly the same pixels. A complete guess
      // cannot be supported, including the case of a lucky exact guess.
      const twin=Array.from(value,(c,i)=>holes.includes(i)?(c==='8'?'7':'8'):c).join('');
      if(twin===value||draw(twin).toDataURL()!==panel.toDataURL())throw Error('Mask mismatch')
    }
    const page=canvas(710,1128), g=ctx(page);
    g.drawImage(guide,0,0);g.imageSmoothingQuality='high';
    g.drawImage(panel,100,393,140,39);
    const shift=op==='screen-up'?-32:op==='screen-down'?54:0;
    const frame=canvas(710,1128), f=ctx(frame);
    f.fillStyle='#252525';f.fillRect(0,0,frame.width,frame.height);
    f.filter='brightness('+light+')';f.drawImage(page,0,shift);f.filter='none';
    // A small check on the *rendered* region catches differences in fonts,
    // antialiasing and brightness between independent baseline invocations.
    const data=f.getImageData(90,386+shift,160,53).data;
    let pixels=2166136261;
    for(const c of data)pixels=Math.imul(pixels^c,16777619);
    panel.width=page.width=0;
    return {frame,font,pixels:pixels>>>0,holes,dx,dy,light,shift}
  }
