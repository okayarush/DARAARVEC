#!/bin/zsh
# scripts/review_sheet.sh <seqdir> <from> <to> <n> <out.jpg> — contact sheet of rendered frames (filenames carry frame numbers)
d=$1; a=$2; b=$3; n=$4; out=$5
files=(${(f)"$(node -e "const fs=require('fs');const f=fs.readdirSync('$d').filter(x=>/\.(jpe?g|png)$/.test(x)).sort();for(let i=0;i<$n;i++){const k=Math.round($a+i*($b-$a)/($n-1));console.log('$d/'+f[k])}")"})
node scripts/contact_sheet.mjs $out 4 $files
