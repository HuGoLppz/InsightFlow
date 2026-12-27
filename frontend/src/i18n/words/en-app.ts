/** Los textos del resto de la aplicación. Un archivo nuevo de `../en/` entra solo. */
export default Object.assign({}, ...Object.values(import.meta.glob(
  ['../en/*.json', '!../en/{common,landing,auth,help,invitations,report}.json'], { eager: true, import: 'default' },
)))
