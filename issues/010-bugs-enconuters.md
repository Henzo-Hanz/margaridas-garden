# Bugfixes necessários atualmente: 

- ### Implementar em meu_perfil/ na parte de " minha segurança " uma opção de remover apenas um dispositivo e corrigir as informações que são apresentadas, pois atualmente somente mostra a data e quando foi "confiado" (trusted)

- ### Implementar uma animação de carregamento em ambos os serviços, tanto garden quando treasury tem um tempo de espera pela resposta do banco, porém atualmente apenas não renderizam os elementos em tela, o que é um erro de UI/EX.

- ### analisar se ha uma maneira de otimizar as querys para o banco, de modo que elas sejam mais rápidas e reduzam a espera por carregamento 

- ### testar FIDO2

- ### fix na mensagem de erro retornada em cadastro, ela vaza quais emails estão cadastrados, substituir por mensagem de erro padrão

- ### funções de notificação de admin via e-mail também devem passar por um bugfix, estão repetindo sem necessidade e mal formatadas/ passando a informação errada

- ### redirecionamento infinito na url de admin, gerando erro 310 - too many requests

