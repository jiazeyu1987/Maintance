function sameCommittedSource(committed,checkout){
 const normalize=bytes=>Buffer.from(bytes.toString('utf8').replace(/\r\n/g,'\n'),'utf8');
 return Buffer.isBuffer(committed)&&Buffer.isBuffer(checkout)&&normalize(committed).equals(normalize(checkout));
}

module.exports={sameCommittedSource};
