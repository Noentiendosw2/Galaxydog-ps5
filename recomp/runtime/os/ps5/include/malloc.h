// Portage PS5 : <malloc.h> de Linux. Le SDK de la console le refuse (« remplacé par <stdlib.h> ») ; FreeBSD range
// malloc_usable_size, dont le runtime se sert (_msize, plat_linux.h), dans <malloc_np.h>. Au lien, malloc et
// malloc_usable_size vont au tas de la plateforme (tools/radv-link.sh de PS5_Vulkan, --wrap).
#pragma once
#include <stdlib.h>
#include <malloc_np.h>
