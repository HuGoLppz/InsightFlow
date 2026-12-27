/** Los textos de lo que ve quien no ha entrado, en un solo archivo compilado. */
export default Object.assign({}, ...Object.values(import.meta.glob(
  ['../en/{common,landing,auth,help,invitations,report}.json'], { eager: true, import: 'default' },
)))
