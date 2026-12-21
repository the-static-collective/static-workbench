// Deliberately narrow policy for the fixed pure-function trial, not a JS sandbox.
export function assertFixtureAst(program){
 const functions=new Set((program.body||[]).filter(n=>n.type==='FunctionDeclaration').map(n=>n.id?.name));
 const blocked=new Set(['eval','Function','fetch','require','process','Bun','Deno','window','document','globalThis']);
 const members=new Set(['eval','Function','constructor','prototype','__proto__','setPrototypeOf','defineProperty']);
 let count=0;
 function walk(node){
  if(!node||typeof node!=='object')return;
  if(++count>10000)throw Error('Fixture AST budget exceeded');
  if(node.type==='Identifier'&&blocked.has(node.name))throw Error('Dynamic execution or ambient effect is outside this fixture policy');
  if(['NewExpression','ImportExpression','ImportDeclaration'].includes(node.type))throw Error('Construction/import outside fixture policy');
  if(node.type==='MemberExpression'&&members.has(node.property?.name??node.property?.value))throw Error('Prototype/dynamic member outside fixture policy');
  if(node.type==='CallExpression'){
   const c=node.callee;
   if(!(c?.type==='Identifier'&&functions.has(c.name))&&!(c?.type==='MemberExpression'&&!c.computed&&c.object?.name==='console'&&c.property?.name==='log'))throw Error('Only fixture functions and console.log are supported');
  }
  for(const value of Object.values(node))if(Array.isArray(value))value.forEach(walk);else if(value&&typeof value==='object')walk(value);
 }walk(program);
}
