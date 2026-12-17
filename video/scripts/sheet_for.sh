#!/bin/zsh
# scripts/sheet_for.sh <dir> <out.jpg> [n=9]  — evenly sampled contact sheet of a frame directory
dir=$1; out=$2; n=${3:-9}
files=(${(f)"$(node -e "const fs=require('fs');const f=fs.readdirSync('$dir').filter(x=>/\.(jpg|png)$/.test(x)).sort();const k=$n;for(let i=0;i<k;i++)console.log('$dir/'+f[Math.floor(i*(f.length-1)/(k-1))])")"})
node scripts/contact_sheet.mjs $out 3 $files
