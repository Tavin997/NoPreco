// O logo do NoPreço (src/assets/logo.webp, com fundo transparente).
// width e height são o tamanho real da imagem: com eles, o navegador reserva o espaço certo
// antes de a imagem chegar, e a página não "pula" quando ela aparece. O tamanho na tela vem
// do CSS de quem usa o logo.
import logoUrl from '../assets/logo.webp'

function Logo({ className }: { className?: string }) {
  return (
    <img
      className={className}
      src={logoUrl}
      alt="NoPreço: compre mais, pague menos"
      width={800}
      height={206}
    />
  )
}

export default Logo
